"""Motor de rito multi-etapa: M0 -> rodadas -> R7 (chancela em laço).

Sem framework e sem LLM: personas são stubs determinísticos. Trocar cada stub por uma
chamada ao modelo não muda o roteador — a máquina (contagem, término, checkpoint) é código.

Uso:
    python motor_estado.py            # retoma de estado.json, se existir
    python motor_estado.py --recomecar
    python motor_estado.py --parar-apos 8   # simula queda após N nós
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator

BASE = Path(__file__).parent
DOC = BASE / "documento.txt"          # insumo (PDF já extraído para texto)
CKPT = BASE / "estado.json"           # checkpoint: um por nó

Severidade = Literal["critica", "alta", "media", "baixa"]

# 1) personas do rito -> mandato
PERSONAS = {
    "P01": "objeto e motivação",
    "P02": "preços e dotação",
    "P03": "base legal",
}

# 2) rodada -> personas que atuam nela (R0..R6 do rito real)
RODADAS = {1: ["P01"], 2: ["P02", "P03"], 3: [], 4: [], 5: [], 6: []}

LIMITE_VOLTAS = 7


class Achado(BaseModel):
    persona: str
    item: str
    dispositivo: str
    severidade: Severidade
    prova: str = Field(min_length=3, description="trecho do documento; sem prova é opinião")
    redacao_substitutiva: str | None = None
    status: Literal["aberto", "aplicado", "descartado"] = "aberto"

    @field_validator("persona")
    @classmethod
    def _no_rito(cls, v: str) -> str:
        if v not in PERSONAS:
            raise ValueError(f"persona fora do rito: {v}")
        return v

    @field_validator("prova")
    @classmethod
    def _prova_obrigatoria(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("achado sem prova é opinião")
        return v


class Estado(BaseModel):
    objeto: str
    rodada: int = 0
    volta: int = 0
    reentradas: int = 0
    achados: list[Achado] = []
    novos_na_passada: int = 0
    veredito: str | None = None
    historico: list[str] = []


# --------------------------------------------------------------------------- #
# Personas: stub = regra sobre o texto. Substituir por chamada ao modelo.
# --------------------------------------------------------------------------- #
def _linha(txt: str, frag: str) -> str:
    return next((l.strip() for l in txt.splitlines() if frag in l), frag)


def p01(txt: str, e: Estado) -> list[Achado]:
    return []          # persona que legitimamente não acha nada: sanidade do critério


def p02(txt: str, e: Estado) -> list[Achado]:
    if "memória de cálculo" in txt.lower():
        return []
    return [Achado(persona="P02", item="Estimativa sem memória de cálculo",
                   dispositivo="norma aplicável, art. X", severidade="alta",
                   prova=_linha(txt, "Estimativa"),
                   redacao_substitutiva="Anexar planilha e memória de cálculo.")]


def p03(txt: str, e: Estado) -> list[Achado]:
    if re.search(r"\bart\.\s*\d+", txt, re.I):
        return []
    return [Achado(persona="P03", item="Fundamentação legal genérica",
                   dispositivo="norma aplicável, art. Y", severidade="alta",
                   prova=_linha(txt, "legislação aplicável"),
                   redacao_substitutiva="nos termos do art. Y da norma aplicável.")]


FN = {"P01": p01, "P02": p02, "P03": p03}


# --------------------------------------------------------------------------- #
# Nós: estado -> estado
# --------------------------------------------------------------------------- #
def _incorporar(e: Estado, novos: list[Achado]) -> Estado:
    """Dedupe por identidade (persona, item) — a volta seguinte reencontra o mesmo defeito."""
    chaves = {(a.persona, a.item) for a in e.achados}
    add = [a for a in novos if (a.persona, a.item) not in chaves]
    return e.model_copy(update={"achados": e.achados + add,
                                "novos_na_passada": e.novos_na_passada + len(add)})


def no_m0(e: Estado) -> Estado:
    txt = DOC.read_text(encoding="utf-8")
    if not txt.strip():
        if e.reentradas >= 3:
            raise RuntimeError("M0: reenquadramento esgotado")
        return e.model_copy(update={"reentradas": e.reentradas + 1,
                                    "historico": e.historico + ["M0 reenquadra"]})
    return e.model_copy(update={"rodada": 1, "historico": e.historico + ["M0 ok, abre R1"]})


def no_rodada(e: Estado) -> Estado:
    txt = DOC.read_text(encoding="utf-8")
    e2 = e
    for p in RODADAS.get(e.rodada, []):
        e2 = _incorporar(e2, FN[p](txt, e))
    novos = e2.novos_na_passada - e.novos_na_passada
    return e2.model_copy(update={"rodada": e.rodada + 1,
                                 "historico": e2.historico + [f"R{e.rodada}: {novos} novo(s)"]})


def no_r7(e: Estado) -> Estado:
    graves = [a for a in e.achados if a.status == "aberto" and a.severidade in ("critica", "alta")]

    def chancela(veredito: str, nota: str) -> Estado:
        novos = [a.model_copy(update={"status": "aplicado"}) if a.status == "aberto" else a
                 for a in e.achados]
        return e.model_copy(update={"achados": novos, "veredito": veredito,
                                    "historico": e.historico + [nota]})

    if not graves:
        return chancela("aprovado", "R7: sem grave — chancela")
    if e.novos_na_passada == 0:                       # devolve por NOVIDADE, não por gravidade
        return chancela("aprovado_com_ressalvas",
                        f"R7: passada sem novidade; {len(graves)} grave(s) com redação substitutiva")
    if e.volta >= LIMITE_VOLTAS:
        return e.model_copy(update={"veredito": "encerrado_por_exaustao",
                                    "historico": e.historico + [f"R7: {LIMITE_VOLTAS} voltas"]})
    return e.model_copy(update={"volta": e.volta + 1, "rodada": 1, "novos_na_passada": 0,
                                "historico": e.historico + [f"R7 devolve -> volta {e.volta + 1}"]})


NOS = {"M0": no_m0, "RODADA": no_rodada, "R7": no_r7}


def roteador(e: Estado) -> str:
    if e.veredito:
        return "FIM"
    if e.rodada == 0:
        return "M0"
    if e.rodada <= 6:
        return "RODADA"
    return "R7"


# --------------------------------------------------------------------------- #
# Checkpoint e execução
# --------------------------------------------------------------------------- #
def salvar(e: Estado) -> None:
    CKPT.write_text(e.model_dump_json(indent=2), encoding="utf-8")


def carregar() -> Estado | None:
    if not CKPT.exists():
        return None
    return Estado.model_validate(json.loads(CKPT.read_text(encoding="utf-8")))


def rodar(estado: Estado | None = None, max_nos: int | None = None, verboso: bool = True) -> Estado:
    e = estado or Estado(objeto="objeto-de-teste")
    passos = 0
    while (nome := roteador(e)) != "FIM":
        rotulo = f"R{e.rodada}" if nome == "RODADA" else nome
        e = NOS[nome](e)
        salvar(e)
        passos += 1
        if verboso:
            print(f"[{passos:02d}] {rotulo:<7} rodada={e.rodada} volta={e.volta} "
                  f"achados={len(e.achados)} novos={e.novos_na_passada}")
        if max_nos and passos >= max_nos:
            return e
    salvar(e)
    return e


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--recomecar", action="store_true")
    ap.add_argument("--parar-apos", type=int, default=None)
    a = ap.parse_args()
    if a.recomecar and CKPT.exists():
        CKPT.unlink()
    e = carregar()
    if e:
        print(f"-- retomando: rodada={e.rodada} volta={e.volta} achados={len(e.achados)}\n")
    e = rodar(e, max_nos=a.parar_apos)
    if e.veredito:
        print(f"\nVEREDITO: {e.veredito} | voltas={e.volta} | achados={len(e.achados)}")
    else:
        print(f"\n-- interrompido: rodada={e.rodada} volta={e.volta} (estado salvo)")


if __name__ == "__main__":
    main()
