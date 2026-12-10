from fpdf import FPDF

def limpar_texto(texto):
    if not texto:
        return ""
    substituicoes = {
        "–": "-", "—": "-", "“": '"', "”": '"',
        "‘": "'", "’": "'", "•": "-", "…": "..."
    }
    for orig, sub in substituicoes.items():
        texto = texto.replace(orig, sub)
    # Garante espaçamento após vírgulas coladas (ex: "SQL,Python" -> "SQL, Python") para quebra natural de palavras
    texto = texto.replace(",", ", ").replace(",  ", ", ")
    return texto.encode("latin-1", "replace").decode("latin-1")

class CurriculoPDF(FPDF):
    def __init__(self, idioma="Português", *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.idioma = idioma

    def header(self):
        pass

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(130, 130, 130)
        label_pag = "Page" if self.idioma == "Inglês" else "Pagina"
        self.cell(0, 8, f"{label_pag} {self.page_no()}", align="R")


def escrever_bloco(pdf, texto, altura=4.8, estilo="", tamanho=9.5, cor=(40, 40, 40)):
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", estilo, tamanho)
    pdf.set_text_color(*cor)
    # wrapmode="WORD" garante que palavras inteiras NUNCA sejam cortadas ao meio
    pdf.multi_cell(pdf.epw, altura, limpar_texto(texto), align="L", wrapmode="WORD")

def adicionar_secao(pdf, titulo):
    pdf.ln(3)
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(20, 55, 95)
    pdf.cell(pdf.epw, 6, limpar_texto(titulo.upper()), ln=True)
    y = pdf.get_y()
    pdf.set_draw_color(20, 55, 95)
    pdf.set_line_width(0.3)
    pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
    pdf.ln(2)

def criar_pdf_curriculo(dados, idioma="Português"):
    pdf = CurriculoPDF(idioma=idioma, orientation="P", unit="mm", format="A4")
    pdf.set_margins(left=14, top=14, right=14)
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    rotulos = {
        "Português": {
            "resumo": "Resumo Profissional",
            "habilidades": "Habilidades Técnicas",
            "experiencia": "Experiência Profissional",
            "projetos": "Projetos Relevantes",
            "formacao": "Formação Acadêmica",
            "certificacoes": "Cursos e Certificações"
        },
        "Inglês": {
            "resumo": "Professional Summary",
            "habilidades": "Technical Skills",
            "experiencia": "Professional Experience",
            "projetos": "Key Projects",
            "formacao": "Education",
            "certificacoes": "Courses & Certifications"
        }
    }.get(idioma, {})

    cab = dados.get("cabecalho", {})
    escrever_bloco(pdf, cab.get("nome", ""), altura=7, estilo="B", tamanho=15, cor=(15, 35, 65))
    escrever_bloco(pdf, cab.get("titulo_alvo", ""), altura=5.5, estilo="B", tamanho=10.5, cor=(60, 90, 120))
    escrever_bloco(pdf, cab.get("contato", ""), altura=4.5, tamanho=9, cor=(70, 70, 70))
    if cab.get("links"):
        escrever_bloco(pdf, cab.get("links", ""), altura=4.5, tamanho=8.5, cor=(30, 80, 140))

    if dados.get("resumo"):
        adicionar_secao(pdf, rotulos["resumo"])
        escrever_bloco(pdf, dados["resumo"])

    if dados.get("habilidades"):
        adicionar_secao(pdf, rotulos["habilidades"])
        for h in dados["habilidades"]:
            linha = f"- {h.get('categoria', '')}: {h.get('itens', '')}"
            escrever_bloco(pdf, linha)

    if dados.get("experiencias"):
        adicionar_secao(pdf, rotulos["experiencia"])
        for exp in dados["experiencias"]:
            titulo_exp = f"{exp.get('cargo', '')} | {exp.get('empresa', '')} ({exp.get('periodo', '')})"
            escrever_bloco(pdf, titulo_exp, altura=5, estilo="B", tamanho=9.8, cor=(25, 25, 25))
            for d in exp.get("destaques", []):
                escrever_bloco(pdf, f"  - {d}", altura=4.6, tamanho=9.2)
            pdf.ln(1.5)

    if dados.get("projetos"):
        adicionar_secao(pdf, rotulos["projetos"])
        for proj in dados["projetos"]:
            texto_proj = f"- {proj.get('nome', '')}: {proj.get('descricao', '')}"
            escrever_bloco(pdf, texto_proj, altura=4.6, tamanho=9.2)

    if dados.get("formacao"):
        adicionar_secao(pdf, rotulos["formacao"])
        for f in dados["formacao"]:
            escrever_bloco(pdf, f"- {f}", altura=4.6, tamanho=9.2)

    if dados.get("certificacoes"):
        adicionar_secao(pdf, rotulos["certificacoes"])
        for c in dados["certificacoes"]:
            escrever_bloco(pdf, f"- {c}", altura=4.6, tamanho=9.2)

    return bytes(pdf.output())
