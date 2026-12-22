#!/usr/bin/env python3
"""Compila os arquivos de conteudo/ em conteudo.json e confere o preenchimento.
Quem edita o site mexe só em conteudo/ e em config.json. Usa só a biblioteca padrão.
Arquivo com erro fica fora do site até ser corrigido; os demais continuam."""
import csv, json, os, re, sys, unicodedata
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).parent
CONT = AQUI / "conteudo"
avisos, erros = [], []


def plano(s): return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().strip()
def canon(s): return re.sub(r"[\s_]+", "-", plano(s))
def rel(p): return p.relative_to(AQUI).as_posix() if isinstance(p, Path) else str(p)
def inteiro(x): return int(x) if x == int(x) else x


def reportar(p, msg, erro=True):
    (erros if erro else avisos).append({"arquivo": rel(p), "msg": msg})
    print(f"::{'error' if erro else 'warning'} file={rel(p)}::{msg}")


def E(*v): return {x: x for x in v}
SIT = {"em-andamento": "go", "paralisada": "stop", "planejamento": "plan", "concluida": "ok"}
TIPO = E("obra", "lei", "programa", "decisao")
INI = E("nao-verificado", "sem-registro", "registrada")
ORC = E("nao-verificado", "sem-registro", "previsto", "empenhado", "pago")
EXE = E("nao-verificado", "nao-iniciada", "em-andamento", "concluida")
CLS = E("cumprida", "parcialmente-cumprida", "nao-cumprida", "em-aberto")
TV = E("previsto", "empenhado", "liquidado", "pago", "outro", "nao-se-aplica")
VR = E("confirmado", "parcialmente-confirmado", "contraditorio", "inconclusivo")
REL = E("contrato", "licitacao", "vinculo", "parceria", "outro")
ENT = E("empresa", "orgao", "agente", "processo", "outro")
PTIPO = E("investigacao", "pergunta", "pedido-de-informacao", "audiencia", "demanda")
PSIT = E("recebida", "em-analise", "em-apuracao", "respondida", "arquivada")
VOTO = E("sim", "nao", "abstencao", "ausente")


# ---------- leitura dos arquivos ----------
def ler(p):
    txt = p.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    m = re.match(r"\s*---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)(.*)", txt, re.S)
    if not m:
        raise ValueError("o arquivo precisa começar com uma linha --- e ter outra linha --- depois dos campos")
    campos, ultimo = {}, None
    for n, linha in enumerate(m.group(1).split("\n"), 2):
        s = linha.strip()
        if not s or s.startswith("#"):
            continue
        if s == "-" or s.startswith("- "):
            if ultimo is None:
                raise ValueError(f"linha {n}: item de lista sem um campo antes (por exemplo 'fontes:')")
            campos[ultimo].append(s[1:].strip())
            continue
        k, sep, v = s.partition(":")
        if not sep:
            raise ValueError(f"linha {n}: use o formato 'campo: valor'")
        k, v = canon(k), v.strip()
        if v:
            campos[k], ultimo = v, None
        else:
            campos[k], ultimo = [], k
    return campos, m.group(2).strip()


def num(s):
    s = str(s).replace("R$", "").strip()
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", s) or "," in s:
        s = s.replace(".", "").replace(",", ".")
    return float(s)


def conv(tipo, v):
    if isinstance(tipo, dict):
        c = canon(v) if isinstance(v, str) else None
        if c not in tipo:
            raise ValueError(f"'{v}' não vale aqui. Use um destes: {', '.join(tipo)}")
        return tipo[c]
    lista = tipo in ("links", "pares", "tl", "votos")
    if not lista and isinstance(v, list):
        raise ValueError("escreva o valor na mesma linha do campo, sem lista")
    if tipo == "texto":
        return v.strip()
    if tipo in ("data", "mes", "dia"):
        s = v.strip()
        ok = re.fullmatch(r"\d{4}-\d{2}-\d{2}", s) if tipo == "dia" else re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", s)
        if not ok:
            raise ValueError("use AAAA-MM-DD" + ("" if tipo == "dia" else " ou AAAA-MM") + ", por exemplo 2026-12-05")
        return s[:7] if tipo == "mes" else s
    if tipo in ("num", "pct"):
        try:
            x = num(v)
        except ValueError:
            raise ValueError("use só números, por exemplo 1500000 ou 1.500.000,50")
        if tipo == "pct" and not 0 <= x <= 100:
            raise ValueError("o percentual vai de 0 a 100")
        return inteiro(x)
    if tipo == "niveis":
        m = {"cidade": "cid", "estado": "est", "brasil": "br"}
        xs = [canon(x) for x in v.split(",") if x.strip()]
        if not xs or any(x not in m for x in xs):
            raise ValueError("use cidade, estado e/ou brasil, separados por vírgula")
        return ",".join(dict.fromkeys(m[x] for x in xs))
    out = []
    for it in (v if isinstance(v, list) else [v]):
        a, sep, b = (x.strip() for x in it.partition("|"))
        if tipo in ("link", "links"):
            if not sep and a.startswith("https://"):
                a, b = re.sub(r"^https://(www\.)?", "", a).split("/")[0], a
            if not b.startswith("https://"):
                raise ValueError(f"em '{it}': use 'Nome da fonte | https://endereço'")
            out.append([a or b, b])
        elif tipo == "pares":
            try:
                out.append([a, inteiro(num(b))])
            except ValueError:
                raise ValueError(f"em '{it}': use 'Nome | valor'")
        elif tipo == "tl":
            if not sep or not b:
                raise ValueError(f"em '{it}': use 'data | o que aconteceu'")
            out.append([a, b])
        elif tipo == "votos":
            if canon(b) not in VOTO:
                raise ValueError(f"em '{it}': use 'Nome | sim', 'nao', 'abstencao' ou 'ausente'")
            out.append([a, VOTO[canon(b)]])
    return out[0] if tipo == "link" else out


def validar(p, c, esq):
    d, ok = {}, True
    for k in c:
        if k not in esq:
            reportar(p, f"o campo '{k}' não existe neste tipo de registro e foi ignorado. Campos válidos: {', '.join(esq)}", False)
    for k, (tipo, obrig) in esq.items():
        v = c.get(k)
        if v is None or v == "" or v == []:
            if obrig:
                reportar(p, f"falta o campo '{k}'")
                ok = False
            continue
        try:
            d[k] = conv(tipo, v)
        except ValueError as e:
            reportar(p, f"campo '{k}': {e}")
            ok = False
    return d, ok


def md_html(t):
    def inline(s):
        s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
        s = re.sub(r"\[([^\]]+)\]\((https://[^\s)]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        return re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)
    out, lista, par = [], None, []

    def fecha():
        nonlocal lista, par
        if par:
            out.append("<p>" + inline(" ".join(par)) + "</p>")
            par = []
        if lista:
            out.append(f"<{lista[0]}>" + "".join(f"<li>{inline(i)}</li>" for i in lista[1]) + f"</{lista[0]}>")
            lista = None
    for l in t.splitlines():
        s = l.strip()
        if not s:
            fecha()
            continue
        mu, mo, mh = re.match(r"[-*]\s+(.*)", s), re.match(r"\d+[.)]\s+(.*)", s), re.match(r"#{2,3}\s+(.*)", s)
        if mh:
            fecha()
            out.append(f"<h3>{inline(mh.group(1))}</h3>")
        elif mu or mo:
            tipo = "ul" if mu else "ol"
            if par:
                out.append("<p>" + inline(" ".join(par)) + "</p>")
                par = []
            if lista and lista[0] != tipo:
                fecha()
            if not lista:
                lista = [tipo, []]
            lista[1].append((mu or mo).group(1))
        else:
            if lista:
                fecha()
            par.append(s)
    fecha()
    return "".join(out)


# ---------- tipos de registro ----------
PROJETO = {"nome": ("texto", 1), "niveis": ("niveis", 1), "area": ("texto", 1), "responsavel": ("texto", 1), "situacao": (SIT, 1),
           "verificado": ("dia", 1), "fontes": ("links", 1), "tipo": (TIPO, 0), "desde": ("mes", 0), "prazo-original": ("mes", 0),
           "prazo-atual": ("mes", 0), "valor": ("num", 0), "executado": ("num", 0), "percentual": ("pct", 0), "empresa": ("texto", 0),
           "entregue": ("texto", 0), "nota": ("texto", 0), "busca": ("texto", 0), "atualizado": ("dia", 0),
           "financiamento": ("pares", 0), "linha-do-tempo": ("tl", 0), "votos": ("votos", 0)}
PROMESSA = {"promessa": ("texto", 1), "quem": ("texto", 1), "cargo": ("texto", 0), "quando": ("data", 1), "origem": ("link", 1),
            "niveis": ("niveis", 1), "area": ("texto", 0), "iniciativa": (INI, 0), "iniciativa-detalhe": ("texto", 0),
            "orcamento": (ORC, 0), "orcamento-detalhe": ("texto", 0), "execucao": (EXE, 0), "classificacao": (CLS, 0),
            "criterio": ("texto", 0), "evidencias": ("links", 0), "verificado": ("dia", 1), "projeto": ("texto", 0)}
VERIF = {"afirmacao": ("texto", 1), "quem": ("texto", 1), "origem": ("link", 1), "data-afirmacao": ("data", 0), "periodo": ("texto", 1),
         "tipo-valor": (TV, 0), "resultado": (VR, 1), "documentos": ("texto", 1), "nao-confirmado": ("texto", 0),
         "criterio": ("texto", 0), "fontes": ("links", 0), "verificado": ("dia", 1)}
CONEXAO = {"de": ("texto", 1), "de-tipo": (ENT, 0), "para": ("texto", 1), "para-tipo": (ENT, 0), "relacao": (REL, 1),
           "descricao": ("texto", 1), "contexto": ("texto", 1), "data": ("data", 0), "valor": ("num", 0), "fontes": ("links", 1),
           "verificado": ("dia", 1)}
EXPLICACAO = {"titulo": ("texto", 1), "resumo": ("texto", 1), "ordem": ("num", 0), "exemplos": ("links", 0)}
PAUTA = {"titulo": ("texto", 1), "tipo": (PTIPO, 1), "situacao": (PSIT, 1), "data": ("data", 1), "descricao": ("texto", 1),
         "resposta": ("texto", 0), "fontes": ("links", 0)}


def pegar(r, d, pares):
    for k, n in pares:
        if k in d:
            r[n] = d[k]
    return r


def m_projeto(p, d, corpo):
    r = {"id": p.stem, "arq": rel(p), "t": d["nome"], "lv": d["niveis"], "cat": d["area"], "who": d["responsavel"], "s": d["situacao"],
         "tipo": d.get("tipo", "obra"), "ver": d["verificado"], "src": d["fontes"], "del": d.get("entregue", ""), "tl": d.get("linha-do-tempo", [])}
    pegar(r, d, (("desde", "d"), ("prazo-original", "orig"), ("prazo-atual", "due"), ("valor", "bud"), ("executado", "sp"),
                 ("percentual", "pct"), ("empresa", "co"), ("nota", "note"), ("busca", "q"), ("atualizado", "info"),
                 ("financiamento", "fin"), ("votos", "votos")))
    if corpo:
        r["corpo"] = md_html(corpo)
    return r


def m_promessa(p, d, corpo):
    cls = d.get("classificacao")
    if cls and not (d.get("criterio") and d.get("evidencias")):
        reportar(p, "classificação ignorada: uma promessa só é classificada com 'criterio' e pelo menos uma 'evidencias'", False)
        cls = None
    r = {"id": p.stem, "arq": rel(p), "t": d["promessa"], "quem": d["quem"], "quando": d["quando"], "fp": d["origem"], "lv": d["niveis"],
         "ini": d.get("iniciativa", "nao-verificado"), "orc": d.get("orcamento", "nao-verificado"),
         "exe": d.get("execucao", "nao-verificado"), "ver": d["verificado"]}
    pegar(r, d, (("cargo", "cargo"), ("area", "cat"), ("iniciativa-detalhe", "inid"), ("orcamento-detalhe", "orcd"),
                 ("evidencias", "ev"), ("projeto", "proj")))
    if cls:
        r["cls"], r["crit"] = cls, d["criterio"]
    return r


def m_verif(p, d, corpo):
    if d["resultado"] != "inconclusivo" and not d.get("fontes"):
        reportar(p, "uma verificação com resultado precisa de pelo menos uma fonte em 'fontes'")
        return None
    r = {"id": p.stem, "arq": rel(p), "afirm": d["afirmacao"], "quem": d["quem"], "orig": d["origem"], "per": d["periodo"],
         "tv": d.get("tipo-valor", "nao-se-aplica"), "res": d["resultado"], "docs": d["documentos"], "ver": d["verificado"],
         "src": d.get("fontes", [])}
    return pegar(r, d, (("data-afirmacao", "dataaf"), ("nao-confirmado", "nao"), ("criterio", "crit")))


def m_conexao(p, d, corpo):
    r = {"id": p.stem, "arq": rel(p), "de": d["de"], "para": d["para"], "rel": d["relacao"], "desc": d["descricao"], "ctx": d["contexto"],
         "src": d["fontes"], "ver": d["verificado"]}
    return pegar(r, d, (("data", "data"), ("valor", "valor"), ("de-tipo", "det"), ("para-tipo", "pat")))


def m_explicacao(p, d, corpo):
    if not corpo:
        reportar(p, "falta o texto da explicação depois da segunda linha ---")
        return None
    r = {"id": p.stem, "arq": rel(p), "t": d["titulo"], "resumo": d["resumo"], "html": md_html(corpo)}
    return pegar(r, d, (("ordem", "ordem"), ("exemplos", "ex")))


def m_pauta(p, d, corpo):
    r = {"id": p.stem, "arq": rel(p), "t": d["titulo"], "tipo": d["tipo"], "sit": d["situacao"], "data": d["data"], "desc": d["descricao"],
         "src": d.get("fontes", [])}
    return pegar(r, d, (("resposta", "resp"),))


def compilar(pasta, esq, montar):
    out = []
    for p in sorted((CONT / pasta).glob("*.md")):
        if p.name.upper().startswith(("LEIA", "README")) or p.name.startswith("_"):
            continue
        try:
            c, corpo = ler(p)
        except ValueError as e:
            reportar(p, str(e))
            continue
        d, ok = validar(p, c, esq)
        if ok:
            r = montar(p, d, corpo)
            if r:
                out.append(r)
    return out


def ler_csv(arq, obrig, mapa, numericas):
    p = CONT / "dinheiro" / arq
    if not p.exists():
        return []
    linhas = [l for l in p.read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n") if l.strip() and not l.lstrip().startswith("#")]
    if len(linhas) < 2:
        return []
    delim = ";" if linhas[0].count(";") > linhas[0].count(",") else ","
    out = []
    for n, row in enumerate(csv.DictReader(linhas, delimiter=delim), 2):
        r = {canon(k): (v or "").strip() for k, v in row.items() if k}
        if not any(r.values()):
            continue
        if any(not r.get(o) for o in obrig):
            reportar(p, f"linha {n}: faltam os campos {', '.join(obrig)}")
            continue
        try:
            reg = {novo: (inteiro(num(r[velho])) if velho in numericas and r.get(velho) else (None if velho in numericas else r.get(velho, "")))
                   for velho, novo in mapa.items()}
        except ValueError:
            reportar(p, f"linha {n}: há um valor que não é número")
            continue
        out.append(reg)
    return out


def configuracao():
    base = {"nome": "Senhor do Vale", "frase": "A memória das decisões públicas", "repositorio": "", "ramo": "main",
            "email_contato": "", "buscas_radar": {}}
    p = AQUI / "config.json"
    try:
        base.update(json.loads(p.read_text(encoding="utf-8")))
    except FileNotFoundError:
        pass
    except ValueError as e:
        reportar(p, f"erro de formato em config.json (falta uma vírgula ou aspas?): {e}")
    if not base.get("repositorio") and os.environ.get("GITHUB_REPOSITORY"):
        base["repositorio"] = os.environ["GITHUB_REPOSITORY"]
    if os.environ.get("GITHUB_REF_NAME") and os.environ.get("GITHUB_EVENT_NAME") in ("push", "schedule", "workflow_dispatch"):
        base["ramo"] = os.environ["GITHUB_REF_NAME"]
    return base


MODELOS = {"projetos": "modelo-projeto.md", "promessas": "modelo-promessa.md", "verificacoes": "modelo-verificacao.md",
           "conexoes": "modelo-conexao.md", "explicacoes": "modelo-explicacao.md", "pautas": "modelo-pauta.md"}


def main():
    dados = {"gerado_em": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "config": configuracao()}
    dados["projetos"] = compilar("projetos", PROJETO, m_projeto)
    dados["promessas"] = compilar("promessas", PROMESSA, m_promessa)
    dados["verificacoes"] = compilar("verificacoes", VERIF, m_verif)
    dados["conexoes"] = compilar("conexoes", CONEXAO, m_conexao)
    dados["explicacoes"] = compilar("explicacoes", EXPLICACAO, m_explicacao)
    dados["pautas"] = compilar("pautas", PAUTA, m_pauta)
    dados["orcamento"] = ler_csv("orcamento.csv", ("ano", "area"), {"ano": "ano", "area": "area", "previsto": "prev", "empenhado": "emp",
                                 "liquidado": "liq", "pago": "pago", "fonte": "fonte"}, ("ano", "previsto", "empenhado", "liquidado", "pago"))
    dados["contratos"] = ler_csv("contratos.csv", ("objeto",), {"numero": "num", "objeto": "obj", "empresa": "emp", "valor": "valor",
                                 "data": "data", "situacao": "sit", "fonte": "fonte"}, ("valor",))
    sobre = CONT / "sobre.md"
    dados["sobre"] = ""
    if sobre.exists():
        try:
            dados["sobre"] = md_html(ler(sobre)[1])
        except ValueError as e:
            reportar(sobre, str(e))
    dados["modelos"] = {k: (AQUI / "modelos" / f).read_text(encoding="utf-8") for k, f in MODELOS.items() if (AQUI / "modelos" / f).exists()}
    dados["avisos"] = avisos + erros
    (AQUI / "conteudo.json").write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    cont = {k: len(v) for k, v in dados.items() if isinstance(v, list) and k != "avisos"}
    print(f"conteudo.json gerado: {cont}; {len(erros)} erro(s), {len(avisos)} aviso(s)")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
