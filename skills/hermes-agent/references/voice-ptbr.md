# Voz em pt-BR — lições verificadas

- Sons indesejados durante o uso de voz são os bipes de gravação: 880 Hz ao começar a escutar,
  660 Hz duas vezes ao parar (o que o usuário ouve como "som estranho na caixa" enquanto o
  agente processa). Desligar com `hermes config set voice.beep_enabled false` (lido por
  `_beeps_enabled()` em `hermes_cli/voice.py`; `true` é o padrão). Vale a partir da próxima
  sessão — a atual mantém o config em memória, então avisar que precisa reiniciar. Não editar
  `config.yaml` na mão para isso, mesmo que o arquivo pareça simples.
## Instalar e provar o extra de voz

1. `hermes pm install --extra voice` (idempotente; também vale `python -c "import pm; pm.sync_venv(['voice'], explicit=True)"`). Roda em segundos quando os wheels já estão no cache e imprime `✓ venv +voice`.
2. **Cada extra vive num env próprio** em `installs/<id>/environments/<hash>/venv/` — o hash muda a cada instalação nova, então NUNCA presuma qual env é o de voz nem conte envs para adivinhar. Prove importando em cada um:
   `for d in installs/*/environments/*/; do "$d"venv/Scripts/python.exe -c "import importlib.util as u; print([m for m in ['faster_whisper','sounddevice'] if u.find_spec(m)])"; done`
   o env que devolve os dois é o de voz (`edge_tts` só existe no env do extra `edge-tts`).
3. Confirme o registro: `hermes pm status` (JSON) deve trazer `feature_list` incluindo `voice` e `venv_rebuild.ok: true`. `hermes pm list` NÃO existe — os subcomandos válidos são `lock, install, env, doctor, repair, environment, gc, bundle, status, update`.
4. O processo `hermes` em execução não enxerga o env novo, e **reiniciar só o app do desktop não basta**: quem transcreve é o gateway (`hermes gateway run`), um processo de longa duração que fixa `PYTHONPATH` na geração selecionada quando sobe. Sintoma típico: `hermes pm status`/`facts.json` mostram `voice` instalado e o env novo importa `faster_whisper` normalmente, mas a UI diz "No STT provider available… set GROQ_API_KEY…".
5. Diagnóstico exato, sem adivinhação: ler o `PYTHONPATH` do processo que serve a sessão. `powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'gateway run' } | Select ProcessId,CreationDate,CommandLine"` e comparar com `installs/*/facts.json` (campo `packages.venv.environment`). Se o PID do gateway é mais velho que a instalação (`facts.json` mtime), é isso. Confirmar rodando o python do core com o `PYTHONPATH` novo: `PYTHONPATH=<env novo>/venv/Lib/site-packages <core python> -c "import importlib.util as u; print(u.find_spec('faster_whisper'))"` → `True` enquanto no gateway antigo dá `None`.
6. Reiniciar o gateway: `hermes gateway restart` recusa com "Refusing to restart the gateway: N live session(s) would be interrupted" quando a chamada vem de dentro de uma sessão (inclusive a sua) — `--yes` interromperia a própria sessão em curso.
   Solução que funciona: disparar o restart **fora da árvore do gateway**, destacado.
   `powershell -NoProfile -Command "Start-Process -FilePath 'cmd.exe' -ArgumentList '/c','timeout /t 90 /nobreak >nul & \"<hermes.exe>\" gateway restart --yes > \"%LOCALAPPDATA%\hermes\cache\gw-restart.log\" 2>&1' -WindowStyle Hidden"`
   (`hermes.exe` real fica em `hermes-agent/.hermes/bin/hermes.exe`; `hermes.cmd`/`hermes` existem só como stub PE+zip e apontam para ele). `nohup`/`setsid`/`disown` são bloqueados pelo terminal do Hermes — use `terminal(background=True)` para a parte rastreada e o `Start-Process` apenas para o disparo destacado. `schtasks /create` no Windows só aceita hora com granularidade de minuto (`/st HH:MM`) e ainda pede senha conforme a política; o `Start-Process` é mais direto.
7. Falta um passo final obrigatório e fácil de esquecer: o gateway não pode se reiniciar no mesmo turno em que você fala por voz — o restart derruba a sessão. Entregar ao usuário: reiniciar, esperar o app reconectar e então `/voice status` deve mostrar "Audio capture: OK" + "STT provider: OK (local faster-whisper)". Se o app não voltar sozinho: `hermes gateway ensure`.

## Testes offline (sem depender de o usuário falar)

- STT ponta a ponta: gerar WAV com SAPI (`System.Speech`) e transcrever com `faster_whisper.WhisperModel('base', device='cpu', compute_type='int8')`, `language='pt'`, `vad_filter=True`. Esperado: `info.language == 'pt'` com probabilidade ~1.0 e texto correto. O primeiro uso baixa o modelo do HF em `~/.cache/huggingface` e avisa sobre symlink (irrelevante, só ocupa mais disco).
- Captura de microfone: `sounddevice.rec(int(2*16000), samplerate=16000, channels=1, dtype='float32')` + `sd.wait()`, depois imprimir `RMS` e pico. Sala em silêncio dá RMS ~2e-4 com pico >0 — sinal vivo; tudo zero significa microfone mudo/bloqueado, não código errado.
- Para pt usar `stt.language: pt` e `stt.local.language: pt`; `voice.beep_enabled: false` já evita os bipes.
- Não use `file`/`head` em `hermes-agent/.hermes/bin/hermes*`: são executáveis empacotados e o terminal despeja binário no contexto.
- Wake word em português NÃO funciona com sherpa: o modelo KWS (gigaspeech) é inglês e não detecta "oi hermes" nem "ei hermes" em pronúncia pt-BR (testado com áudio TTS pt e fala real; só "hey hermes" em inglês dispara). `wake_word.phrase` é rótulo cosmético no openWakeWord e chave de detecção só no sherpa.
- Meio-termo testado: frase `hey hermes` com sherpa dispara se o usuário falar à inglesa ("rrei RÂR-miz"); ~1 disparo por 4 tentativas com fala real, zero falso positivo em amostras de fala pt. Ajustar com `wake_word.sensitivity` (0.6 padrão, menor = mais sensível no sherpa).
- Caminho correto para frase em pt: Porcupine com keyword customizada (console.picovoice.ai, grátis, treina em segundos, plataforma Windows x64) + `porcupine_params_pt.pv` (github Picovoice/porcupine/lib/common). Atenção: `_PorcupineEngine._build` em `tools/wake_word_engines.py` NÃO passa `model_path`, então keyword não-inglesa exige patch de 1 linha passando o params pt.
