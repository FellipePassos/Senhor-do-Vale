#!/usr/bin/env python3
"""Senhor do Vale: coleta automática.
1) Projetos atuais do ObrasGov.br (API aberta do Governo Federal) -> projetos.json
2) Notícias por projeto curado e por nível (feeds RSS públicos) -> noticias.json
As buscas de notícias vêm do campo 'busca' de cada projeto em conteudo/ e de 'buscas_radar' em config.json.
Usa só a biblioteca padrão. Se uma fonte falhar, os dados antigos dela são mantidos."""
import json, sys, time, re, unicodedata, urllib.request, urllib.parse, email.utils
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).parent
UA = {"User-Agent": "SenhorDoVale/1.0 (monitor de obras publicas)", "Accept": "application/json, application/rss+xml, */*"}
OG = "https://api-publica.obrasgov.gestao.gov.br/obras"
UFS = "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split()
POR_UF = 100   # projetos em execução por estado no nível Brasil
PAUSA = 1.2    # a API aceita 60 consultas por minuto


def agora(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def plano(s): return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
def chave(s): return re.sub(r"[^a-z0-9]", "", plano(s))
def log(*a): print(*a, file=sys.stderr)
def ler_json(nome, padrao):
    try: return json.loads((AQUI / nome).read_text(encoding="utf-8"))
    except Exception: return padrao


def baixar(url, tentativas=3):
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return r.read()
        except Exception:
            if i == tentativas - 1:
                raise
            time.sleep(3 * (i + 1))


# ---------- ObrasGov ----------
def og_pagina(**filtros):
    corpo = json.loads(baixar(OG + "/projeto-investimento?" + urllib.parse.urlencode(filtros)))
    if not isinstance(corpo, dict) or not isinstance(corpo.get("data"), list):
        raise ValueError("resposta fora do formato esperado")
    return corpo


def og_todas(uf, situacao, max_paginas=40):
    itens, p = [], 1
    while True:
        c = og_pagina(uf_principal=uf, situacao=situacao, pagina=p, tamanho_da_pagina=200)
        itens += c["data"]
        time.sleep(PAUSA)
        if p >= (c.get("total_pages") or 1) or p >= max_paginas:
            return itens
        p += 1


def achar(r, *partes, evitar=()):
    for k, v in r.items():
        n = chave(k)
        if (all(p in n for p in partes) and not any(x in n for x in evitar)
                and isinstance(v, (str, int, float)) and not isinstance(v, bool) and v != ""):
            return v
    return None


def numero(v):
    if v is None: return None
    if isinstance(v, (int, float)): return float(v)
    s = str(v).replace("R$", "").strip()
    if "," in s: s = s.replace(".", "").replace(",", ".")
    try: return float(s)
    except ValueError: return None


def mapear(r, uf):
    ex = [e["nome_organizacao"] for e in (r.get("executores") or []) if isinstance(e, dict) and e.get("nome_organizacao")]
    v = numero(achar(r, "valor", "invest") or achar(r, "valor", "previst") or achar(r, "vl", "invest"))
    p = numero(achar(r, "percentual", "fisic") or achar(r, "percentual"))
    if p is not None and not 0 <= p <= 100: p = None
    m = achar(r, "municipio")
    c = achar(r, "natureza") or achar(r, "tipo", evitar=("situacao",))
    return {"id": r["id_projeto_investimento"], "t": (r.get("desc_nome") or "").strip(), "s": r.get("situacao"),
            "i": r.get("dt_inicial_prevista"), "f": r.get("dt_final_prevista"), "ex": ex[:3], "uf": uf,
            "m": m if isinstance(m, str) else None, "c": c if isinstance(c, str) else None, "v": v, "p": p}


def projetos():
    itens, vistos, amostra, falhas = [], set(), [], 0

    def add(r, uf, lv):
        i = r.get("id_projeto_investimento")
        if not i or i in vistos or not r.get("desc_nome"): return
        vistos.add(i)
        if len(amostra) < 2: amostra.append(r)
        d = mapear(r, uf); d["lv"] = lv; itens.append(d)
    for sit in ("Em execução", "Paralisada"):
        try:
            for r in og_todas("SC", sit):
                jar = "jaragua do sul" in plano(json.dumps(r, ensure_ascii=False))
                add(r, "SC", "cid,est,br" if jar else "est,br")
        except Exception as e:
            falhas += 1; log("falhou ObrasGov SC", sit, "->", e)
    for uf in UFS:
        if uf == "SC": continue
        try:
            for r in og_pagina(uf_principal=uf, situacao="Em execução", pagina=1, tamanho_da_pagina=POR_UF)["data"]:
                add(r, uf, "br")
        except Exception as e:
            falhas += 1; log("falhou ObrasGov", uf, "->", e)
        time.sleep(PAUSA)
    if not itens:
        log("ObrasGov: nenhum projeto coletado; projetos.json mantido"); return 0
    try: fonte = json.loads(baixar(OG + "/data-atualizacao")).get("data_ultima_atualizacao")
    except Exception: fonte = None
    itens.sort(key=lambda d: (d["f"] or "9999", d["t"]))
    (AQUI / "projetos.json").write_text(json.dumps({"gerado_em": agora(), "fonte_atualizada_em": fonte, "itens": itens},
        ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    cob = {k: sum(1 for d in itens if d[k] is not None) for k in ("v", "p", "m", "c")}
    (AQUI / "amostra_obrasgov.json").write_text(json.dumps({"campos_preenchidos": cob, "total": len(itens),
        "registros_brutos": amostra}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"ObrasGov: {len(itens)} projetos, {falhas} falhas. Preenchidos: {cob}")
    return len(itens)


# ---------- Notícias ----------
def noticias(consulta, n=6):
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": consulta + " when:365d", "hl": "pt-BR", "gl": "BR", "ceid": "BR:pt-419"})
    vistos, saida = set(), []
    for it in ET.fromstring(baixar(url)).iter("item"):
        t = (it.findtext("title") or "").strip()
        u = (it.findtext("link") or "").strip()
        f = (it.findtext("source") or "").strip()
        if f and t.endswith(" - " + f): t = t[: -len(f) - 3]
        try: d = email.utils.parsedate_to_datetime(it.findtext("pubDate")).date().isoformat()
        except Exception: d = ""
        k = re.sub(r"\W+", " ", t.lower()).strip()
        if not t or not u.startswith("https://") or k in vistos: continue
        vistos.add(k); saida.append({"t": t, "u": u, "f": f, "d": d})
    saida.sort(key=lambda x: x["d"], reverse=True)
    return saida[:n]


def noticias_todas():
    cont, cfg = ler_json("conteudo.json", {}), ler_json("config.json", {})
    antigo = ler_json("noticias.json", {})
    res = {"gerado_em": antigo.get("gerado_em"), "porobra": antigo.get("porobra", {}), "radar": antigo.get("radar", {})}
    pedidos = [(res["porobra"], p["id"], p["q"]) for p in cont.get("projetos", []) if p.get("q")]
    pedidos += [(res["radar"], k, q) for k, q in (cfg.get("buscas_radar") or {}).items()]
    ok = falhas = 0
    for alvo, k, consulta in pedidos:
        try: alvo[k] = noticias(consulta); ok += 1
        except Exception as e: falhas += 1; log("falhou:", consulta, "->", e)
        time.sleep(1.5)
    if not ok:
        log("Notícias: nenhuma consulta funcionou; noticias.json mantido"); return 0
    res["gerado_em"] = agora()
    (AQUI / "noticias.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Notícias: {ok} consultas ok, {falhas} falhas")
    return ok


def main():
    a = projetos()
    b = noticias_todas()
    return 0 if (a or b) else 1


if __name__ == "__main__":
    sys.exit(main())
