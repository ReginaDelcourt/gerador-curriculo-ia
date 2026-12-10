import json
import re
import time
from datetime import datetime, timezone
import urllib.request
from google import genai
from google.genai import types

try:
    from ddgs import DDGS
except ImportError:
    DDGS = None

def _requisicao_json(url, timeout=8):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; RadarVagas/1.0)",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))

def _calcular_dias_aberta(data_iso):
    if not data_iso:
        return None
    try:
        texto_data = str(data_iso).strip()[:19]
        if "T" in texto_data:
            dt = datetime.fromisoformat(texto_data.replace("Z", "")).replace(tzinfo=timezone.utc)
        else:
            dt = datetime.strptime(texto_data[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)

        agora = datetime.now(timezone.utc)
        dias = (agora - dt).days
        if dias < 0:
            dias = 0
        if dias > 7:
            return -1
        return dias
    except Exception:
        return None

def _formatar_texto_dias(dias):
    if dias is None:
        return "Últimos 7 dias"
    if dias == 0:
        return "Publicada hoje"
    if dias == 1:
        return "Há 1 dia"
    return f"Há {dias} dias"

def _vaga_parece_encerrada(titulo, descricao):
    texto = f"{titulo} {descricao}".lower()
    sinais_encerrada = [
        "não aceita mais candidaturas",
        "vaga encerrada",
        "processo encerrado",
        "no longer accepting applications",
        "this job is closed",
        "job has expired",
        "vaga expirada",
        "inscrições encerradas",
    ]
    return any(sinal in texto for sinal in sinais_encerrada)

def _extrair_palavras_chave(cargos_chave):
    palavras = set()
    ignorar = {"de", "da", "do", "em", "para", "com", "e", "ou", "a", "o"}
    for c in cargos_chave:
        for token in c.lower().split():
            limpo = re.sub(r"[^a-zà-ú0-9]", "", token)
            if len(limpo) > 2 and limpo not in ignorar:
                palavras.add(limpo)

    traducoes = {
        "dados": "data",
        "analista": "analyst",
        "engenheiro": "engineer",
        "cientista": "scientist",
        "sustentabilidade": "sustainability",
        "energia": "energy",
    }
    extras = {traducoes[p] for p in palavras if p in traducoes}
    return palavras.union(extras)

def _buscar_ddgs_ampliado(cargos_chave, modelo_trabalho, localidade="Rio de Janeiro", empresas_alvo=None):
    """
    Executa buscas segmentadas em dois blocos de plataformas + empresas-alvo
    (incluindo LinkedIn, Gupy, Sólides, Greenhouse, Lever, Vagas.com, Radix e Vale).
    """
    if DDGS is None:
        return []

    resultados_coletados = []
    mod = modelo_trabalho if modelo_trabalho and modelo_trabalho != "Todos" else ""
    loc = localidade.strip() if (localidade and modelo_trabalho != "Remoto") else ""

    # Bloco 1: Grandes plataformas ATS (LinkedIn, Gupy, Sólides)
    bloco_ats_br = "(site:linkedin.com OR site:gupy.io OR site:solides.com.br OR site:vagas.com.br)"
    # Bloco 2: Plataformas globais / tech + portais corporativos (Greenhouse, Lever, Vale, Radix)
    bloco_corp = "(site:greenhouse.io OR site:lever.co OR site:vale.com OR site:radixeng.com.br OR site:kenoby.com)"

    try:
        with DDGS() as ddgs:
            # 1. Busca por cargo nos dois blocos de plataformas
            for cargo in cargos_chave[:4]:
                termo = cargo.strip()
                if not termo:
                    continue

                for grupo_sites in [bloco_ats_br, bloco_corp]:
                    query = f"{termo} {mod} {loc} {grupo_sites}".strip()
                    itens = ddgs.text(query, region="br-pt", timelimit="w", max_results=10)
                    for r in itens:
                        titulo = r.get("title", "").strip()
                        resumo = r.get("body", "")[:350]
                        if _vaga_parece_encerrada(titulo, resumo):
                            continue
                        resultados_coletados.append({
                            "titulo": titulo,
                            "link": r.get("href", "").strip(),
                            "dias_aberta": "Últimos 7 dias",
                            "dias_num": 3,
                            "fonte": f"Portal ({loc or 'Brasil'})",
                            "descricao_curta": resumo,
                        })
                    time.sleep(0.35)

            # 2. Busca dedicada por Empresas-Alvo (ex: Radix, Vale, Petrobras, Engie, Eneva)
            if empresas_alvo:
                termo_principal = cargos_chave[0].strip() if cargos_chave else "Dados"
                for emp in empresas_alvo[:6]:
                    emp_limpa = emp.strip()
                    if not emp_limpa:
                        continue
                    query_emp = f'"{emp_limpa}" {termo_principal} vaga {loc} (site:gupy.io OR site:https://linkedin.com OR site:solides.com.br OR site:vale.com OR site:radixeng.com.br)'.strip()
                    itens_emp = ddgs.text(query_emp, region="br-pt", timelimit="w", max_results=6)
                    for r in itens_emp:
                        titulo = r.get("title", "").strip()
                        resumo = r.get("body", "")[:350]
                        if _vaga_parece_encerrada(titulo, resumo):
                            continue
                        resultados_coletados.append({
                            "titulo": f"[{emp_limpa}] {titulo}",
                            "link": r.get("href", "").strip(),
                            "dias_aberta": "Últimos 7 dias",
                            "dias_num": 2,
                            "fonte": f"Empresa-Alvo ({emp_limpa})",
                            "descricao_curta": resumo,
                        })
                    time.sleep(0.35)
    except Exception:
        pass

    return resultados_coletados

def _buscar_github_vagas_br_7dias(palavras):
    vagas = []
    repos = ["datascience-br/vagas", "backend-br/vagas", "frontendbr/vagas"]
    base_api = "https://github.com" + "/repos/"

    for repo in repos:
        try:
            url = f"{base_api}{repo}/issues?state=open&sort=created&direction=desc&per_page=30"
            issues = _requisicao_json(url)
            for issue in issues:
                if "pull_request" in issue:
                    continue
                dias = _calcular_dias_aberta(issue.get("created_at"))
                if dias is None or dias < 0:
                    continue

                titulo = issue.get("title", "")
                labels = " ".join(lbl.get("name", "") for lbl in issue.get("labels", []))
                texto = f"{titulo} {labels}".lower()
                if any(p in texto for p in palavras):
                    vagas.append({
                        "titulo": titulo,
                        "link": issue.get("html_url", ""),
                        "dias_aberta": _formatar_texto_dias(dias),
                        "dias_num": dias,
                        "fonte": f"GitHub ({repo})",
                        "descricao_curta": (issue.get("body") or "")[:350],
                    })
        except Exception:
            continue
    return vagas

def _buscar_remotive_e_arbeitnow_7dias(palavras):
    vagas = []

    try:
        url_remotive = "https://remotive.com" + "/api/remote-jobs?limit=60"
        data = _requisicao_json(url_remotive)
        for job in data.get("jobs", []):
            dias = _calcular_dias_aberta(job.get("publication_date"))
            if dias is None or dias < 0:
                continue
            titulo = job.get("title", "")
            if any(p in titulo.lower() for p in palavras):
                vagas.append({
                    "titulo": f"{titulo} - {job.get('company_name', '')}",
                    "link": job.get("url", ""),
                    "dias_aberta": _formatar_texto_dias(dias),
                    "dias_num": dias,
                    "fonte": f"Remotive ({job.get('candidate_required_location', 'Remoto')})",
                    "descricao_curta": re.sub(r"<[^>]+>", " ", job.get("description", ""))[:350],
                })
    except Exception:
        pass

    try:
        url_arbeit = "https://arbeitnow.com" + "/api/job-board-api"
        data = _requisicao_json(url_arbeit)
        agora_ts = datetime.now(timezone.utc).timestamp()
        for job in data.get("data", [])[:80]:
            created_ts = job.get("created_at")
            if isinstance(created_ts, (int, float)):
                dias = int((agora_ts - created_ts) // 86400)
                if dias > 7:
                    continue
                dias = max(0, dias)
            else:
                continue

            titulo = job.get("title", "")
            tags = " ".join(job.get("tags", []))
            if any(p in f"{titulo} {tags}".lower() for p in palavras):
                vagas.append({
                    "titulo": f"{titulo} - {job.get('company_name', '')}",
                    "link": job.get("url", ""),
                    "dias_aberta": _formatar_texto_dias(dias),
                    "dias_num": dias,
                    "fonte": f"Arbeitnow ({job.get('location', 'Remoto')})",
                    "descricao_curta": re.sub(r"<[^>]+>", " ", job.get("description", ""))[:350],
                })
    except Exception:
        pass

    return vagas

def buscar_vagas_web(cargos_chave, modelo_trabalho="Remoto", localidade="Rio de Janeiro", empresas_alvo=None):
    """Retorna até 50 vagas abertas nos últimos 7 dias em portais BR, empresas-alvo e APIs globais."""
    palavras = _extrair_palavras_chave(cargos_chave)
    if not palavras:
        palavras = {"data", "dados", "analytics", "python", "sql", "bi"}

    brutas = []
    links_vistos = set()

    brutas.extend(_buscar_ddgs_ampliado(cargos_chave, modelo_trabalho, localidade, empresas_alvo))

    vagas_gh = _buscar_github_vagas_br_7dias(palavras)
    if modelo_trabalho in ["Presencial", "Híbrido"] and localidade.strip():
        loc_lower = localidade.strip().lower()
        vagas_gh = [
            v for v in vagas_gh
            if loc_lower in f"{v['titulo']} {v['descricao_curta']}".lower()
            or ("rj" in f"{v['titulo']}".lower() and "rio" in loc_lower)
        ]
    brutas.extend(vagas_gh)

    if modelo_trabalho in ["Remoto", "Todos"]:
        brutas.extend(_buscar_remotive_e_arbeitnow_7dias(palavras))

    brutas.sort(key=lambda x: x.get("dias_num", 7))

    unicas = []
    for item in brutas:
        link = item.get("link", "")
        if link and link not in links_vistos:
            links_vistos.add(link)
            unicas.append(item)

    return unicas[:50]

def ranquear_vagas_com_gemini(api_key, perfil_mestre, vagas_brutas, preferencias_extras=""):
    """Ranqueia até 25 vagas dos últimos 7 dias preservando há quantos dias estão abertas."""
    if not vagas_brutas:
        return []

    client = genai.Client(api_key=api_key)
    modelos = ["gemini-3.5-flash-lite", "gemini-2.5-flash"]

    prompt = f"""
    Você é um headhunter técnico especializado em Dados, Analytics, Engenharia e Sustentabilidade (ESG).
    Analise a lista de VAGAS RECENTES (últimos 7 dias) abaixo e compare cada uma com o PERFIL MESTRE do candidato.

    Preferências adicionais do candidato: {preferencias_extras or "Nenhuma especificada."}

    Tarefas:
    1. Descarte apenas links que claramente NÃO sejam vagas de emprego (ex: páginas iniciais sem vaga, artigos de blog, vagas encerradas).
    2. Para cada vaga válida, calcule um índice de aderência (score de 0 a 100) baseado no PERFIL MESTRE.
    3. Extraia o nome limpo do cargo e o nome da empresa/fonte.
    4. Preserve exatamente o campo "dias_aberta" recebido na entrada.
    5. Escreva uma justificativa objetiva (1 frase) conectando a vaga ao perfil.
    6. Retorne até 25 vagas ordenadas do maior score para o menor score.

    Retorne APENAS um JSON válido com esta estrutura exata:
    {{
      "vagas_ranqueadas": [
        {{
          "cargo": "Nome limpo da vaga",
          "empresa": "Nome da empresa",
          "score": 88,
          "dias_aberta": "Há 2 dias",
          "motivo_match": "Resumo de 1 linha conectando a vaga ao perfil.",
          "link": "URL exata da vaga"
        }}
      ]
    }}

    ---
    PERFIL MESTRE:
    {perfil_mestre[:6500]}

    ---
    VAGAS ENCONTRADAS:
    {json.dumps(vagas_brutas, ensure_ascii=False)}
    """

    ultimo_erro = ""
    for modelo in modelos:
        for _ in range(2):
            try:
                response = client.models.generate_content(
                    model=modelo,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.2,
                        response_mime_type="application/json",
                    ),
                )
                resultado = json.loads(response.text)
                return resultado.get("vagas_ranqueadas", [])
            except Exception as e:
                ultimo_erro = str(e)
                if any(cod in ultimo_erro for cod in ["503", "UNAVAILABLE", "429"]):
                    time.sleep(1.5)
                    continue
                break

    raise RuntimeError(f"Erro ao ranquear vagas com Gemini: {ultimo_erro}")

