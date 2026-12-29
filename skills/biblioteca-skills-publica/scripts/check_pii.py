#!/usr/bin/env python3
"""Portao de PII/segredo para publicar skills em repo publico.

Uso:
    python check_pii.py [caminho ...]     # default: diretorio atual
    python check_pii.py . --json          # saida para CI
    python check_pii.py . --allow-term SEI    # isenta um termo (nomes de sistema)

Sai 0 se limpo, 1 se achou algo. Cada achado traz arquivo, linha, regra e a dica de correcao.
A regra e burra de proposito: prefere falso positivo a vazamento.
Opt-out por linha: escreva o marcador pii-allow na propria linha.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

EXT = {".md", ".py", ".ps1", ".sh", ".yaml", ".yml", ".json", ".txt", ".csv", ".html"}

# Primeiros nomes comuns no servico publico brasileiro. Base para achar "Nome Sobrenome".
# Nao e exaustiva: o portao pega o obvio, o revisor pega o resto.
NOMES_BR = {
    "Aline", "Ana", "Anderson", "Andre", "André", "Antonio", "Antônio", "Beatriz", "Bruno",
    "Caio", "Camila", "Carla", "Carlos", "Carolina", "Claudia", "Cláudia", "Cristiane", "Daniel",
    "Daniela", "Davi", "Debora", "Débora", "Diego", "Eduardo", "Elaine", "Elias", "Erika", "Érika",
    "Fabio", "Fábio", "Fabricio", "Fabrício", "Felipe", "Fernanda", "Fernando", "Flavio", "Flávio",
    "Gabriel", "Gabriela", "Geraldo", "Gilberto", "Giovana", "Gustavo", "Helena", "Henrique",
    "Igor", "Isabel", "Iury", "Jaime", "Joana", "Joao", "João", "Jorge", "Jose", "José",
    "Juliana", "Julio", "Júlio", "Kamila", "Karine", "Larissa", "Leonardo", "Leticia", "Letícia",
    "Lucas", "Lucia", "Lúcia", "Luciana", "Luis", "Luís", "Luiz", "Manoel", "Manuel", "Marcelo",
    "Marcia", "Márcia", "Marcio", "Márcio", "Marcos", "Maria", "Mariana", "Mario", "Mário",
    "Mateus", "Matheus", "Mauricio", "Maurício", "Michelle", "Nathalia", "Nelson", "Nina",
    "Otavio", "Otávio", "Patricia", "Patrícia", "Paula", "Paulo", "Pedro", "Priscila", "Rafael",
    "Raquel", "Regina", "Renata", "Renato", "Ricardo", "Roberta", "Roberto", "Rodrigo", "Rogerio",
    "Rogério", "Ronaldo", "Rosa", "Sabrina", "Samuel", "Sandra", "Sergio", "Sérgio", "Silvio",
    "Simone", "Sofia", "Tatiana", "Thais", "Thaís", "Thiago", "Tiago", "Vanessa", "Vera", "Vitor",
    "Vítor", "Vitoria", "Vitória", "Wagner", "Wesley", "William", "Yuri",
}

REGRAS = [
    ("email_nominal", re.compile(r"\b[a-z]{2,}\.[a-z]{2,}@(?:ebserh|hubrasil|gmail|outlook|hotmail)\.[a-z.]{2,}\b", re.I),
     "e-mail nominal: troque por {{EMAIL_SETOR}} ou dominio de exemplo"),
    ("email_qualquer", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]{2,}\b"),
     "e-mail: placeholder ou dominio de exemplo (exemplo.gov.br)"),
    ("cpf", re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"),
     "CPF: remova"),
    ("cnpj", re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b"),
     "CNPJ: remova ou {{CNPJ_UNIDADE}}"),
    ("login_com_unidade", re.compile(r"\b[a-z]{2,}\.[a-z]{2,}\d{0,3}/(?:HU|SEDE|SIF|UMP|UPO|SETISD|DTI|GAD|DLIH)"),
     "login funcional com unidade: troque por {{LOGIN_SEI}}"),
    ("caminho_usuario", re.compile(r"[A-Za-z]:\\{1,2}Users\\{1,2}[\w.]+"),
     "caminho com nome de usuario: %USERPROFILE% ou ~"),
    ("uuid", re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I),
     "UUID de item/objeto: remova, use o nome do item"),
    ("matricula", re.compile(r"\bmatr[ií]cula[:\s]*\d{6,}\b", re.I),
     "matricula: remova"),
    ("telefone", re.compile(r"\+?55\s?\(?\d{2}\)?\s?9?\d{4}[-\s]?\d{4}\b"),
     "telefone: remova"),
    ("senha_literal", re.compile(r"(?i)\b(?:senha|password|passwd)\b\s*[:=]\s*[^\s\"'{}<>(),\[\]]{6,}"),
     "senha literal: nunca"),
    ("token", re.compile(r"\b(ghp_|github_pat_|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-)"),  # pii-allow: so o prefixo
     "token/chave de API: revogue e remova"),
    ("tratamento_nome", re.compile(r"\b(?:Sr\.|Sra\.|Dr\.|Dra\.)\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ][a-záéíóúâêôãõç]+"),
     "tratamento + nome: use papel ({{GESTOR_UNIDADE}})"),
    ("nome_pessoa", re.compile(r"\b(?:" + "|".join(sorted(NOMES_BR, key=len, reverse=True)) +
                               r")\s+(?:d[aeo]s?\s+)?[A-ZÁÉÍÓÚÂÊÔÃÕÇ][a-záéíóúâêôãõç]{2,}\b"),
     "nome de pessoa: use papel ({{GESTOR_UNIDADE}}, {{FISCAL_CONTRATO}})"),
]

# Nomes de sistema que o repo pode citar legitimamente.
ALLOWLIST_DEFAULT = {
    "SEI", "Ebserh", "HUBrasil", "Arkmeds", "Mentorh", "SIGP", "GovBR",
    "exemplo.gov.br", "dominio.gov.br", "usuario@exemplo.gov.br",
}


def varrer(base: str, allow: set[str]) -> list[dict]:
    achados = []
    if os.path.isfile(base):
        alvos = [base]
    else:
        alvos = []
        for dp, dn, fn in os.walk(base):
            dn[:] = [d for d in dn if d not in {".git", "__pycache__", "node_modules", ".venv"}]
            alvos += [os.path.join(dp, f) for f in fn if os.path.splitext(f)[1].lower() in EXT]
    raiz = base if os.path.isdir(base) else os.path.dirname(base)
    for p in alvos:
        try:
            txt = open(p, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        for i, linha in enumerate(txt.splitlines(), 1):
            if "pii-allow" in linha:
                continue
            resto = linha
            for a in allow:
                resto = resto.replace(a, "")
            for nome, rx, dica in REGRAS:
                m = rx.search(resto)
                if m:
                    achados.append({
                        "arquivo": os.path.relpath(p, raiz),
                        "linha": i,
                        "regra": nome,
                        "trecho": m.group(0)[:60],
                        "dica": dica,
                    })
    return achados


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("caminhos", nargs="*", default=["."])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--allow-term", action="append", default=[])
    a = ap.parse_args()
    allow = ALLOWLIST_DEFAULT | set(a.allow_term)
    base = a.caminhos[0] if a.caminhos else "."
    achados = varrer(base, allow)
    if a.json:
        print(json.dumps({"ok": not achados, "total": len(achados), "achados": achados},
                         ensure_ascii=False, indent=1))
    else:
        for x in achados:
            print(f"{x['arquivo']}:{x['linha']}: [{x['regra']}] {x['trecho']}  -> {x['dica']}")
        print(f"\n{len(achados)} achado(s)." if achados else "limpo.")
    return 1 if achados else 0


if __name__ == "__main__":
    sys.exit(main())
