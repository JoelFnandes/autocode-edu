import streamlit as st
import google.generativeai as genai
import json
import pandas as pd
import plotly.express as px
from io import StringIO

# --- CONFIGURAÇÃO VISUAL ---
st.set_page_config(page_title="AutoCode-Edu Final", page_icon="🎓", layout="wide")

# --- FUNÇÕES ---
def limpar_json(texto):
    return texto.replace("```json", "").replace("```", "")

def carregar_dados(arquivo):
    if arquivo.name.endswith('.csv'):
        return pd.read_csv(arquivo)
    else:
        return pd.read_excel(arquivo)

# --- CABEÇALHO ---
st.title("🎓 AutoCode-Edu: Sistema de Codificação Qualitativa")
st.markdown("Diagnóstico automático de compreensão, categorização de erros e sugestão de intervenção.")
st.divider()

# --- SIDEBAR ---
with st.sidebar:
    st.header("⚙️ Configuração")
    
    # Tenta pegar do Secrets (Cloud) ou pede manual (Local)
    try:
        if "GOOGLE_API_KEY" in st.secrets:
            api_key = st.secrets["GOOGLE_API_KEY"]
        else:
            api_key = st.text_input("API Key:", type="password")
    except:
        # Se der erro ao procurar o arquivo de secrets (comum no PC local),
        # ele cai aqui e pede a senha manualmente sem travar.
        api_key = st.text_input("API Key:", type="password")
    
    modelo = st.selectbox("Modelo", ["gemini-2.5-flash", "gemini-1.5-flash"])
    st.info("Dica: Use a aba 'Digitar/Colar' para testes rápidos sem arquivos.")

# --- INTERFACE PRINCIPAL ---
col_input, col_contexto = st.columns([1, 1])

df_original = None

with col_input:
    st.subheader("1. Entrada de Dados")

    tab_manual, tab_upload = st.tabs(["✍️ Digitar/Colar", "📁 Upload Arquivo"])

     # --- ABA 1: MANUAL ---
    with tab_manual:
        st.markdown("Cole seus dados no formato **CSV** (separado por vírgula).")
        texto_padrao = "Aluno,Resposta\nJoão,A mitose gera duas células iguais.\nMaria,A meiose serve para reprodução.\nPedro,Não sei a resposta."
        texto_input = st.text_area("Cole aqui (Cabeçalho na 1ª linha):", height=150, value=texto_padrao)

        if texto_input:
            try:
                df_original = pd.read_csv(StringIO(texto_input))
            except Exception as e:
                st.warning("Formato inválido. Use vírgulas.")

    # --- ABA 2: UPLOAD (COM O BOTÃO DE MODELO DE VOLTA) ---
    with tab_upload:
        arquivo = st.file_uploader("Excel (.xlsx) ou CSV", type=['xlsx', 'csv'])

        # O Botão para modelo de planilha! 👇
        csv_exemplo = "Aluno,Resposta\nJoel,A mitose gera duas células iguais.\nWendell,A meiose serve para o corpo crescer.\nMaria,Não lembro."
        st.download_button("📥 Baixar Planilha Modelo (.csv)", csv_exemplo, "modelo_aula.csv", "text/csv")

        if arquivo:
            try:
                df_original = carregar_dados(arquivo)
                st.success(f"Arquivo carregado! {len(df_original)} linhas encontradas.")
            except Exception as e:
                st.error(f"Erro ao ler arquivo: {e}")

with col_contexto:
    st.subheader("2. Contexto Pedagógico")
    enunciado = st.text_area("Enunciado da Questão", height=80, value="Explique a diferença entre Mitose e Meiose.")
    gabarito = st.text_area("Gabarito / Objetivo de Aprendizagem", height=80, value="Mitose: 2 células iguais (crescimento). Meiose: 4 gametas (reprodução).")

# --- LÓGICA DE ANÁLISE ---
if df_original is not None:
    st.divider()

    st.write("### 🔍 Prévia dos Dados")
    st.dataframe(df_original.head(3), use_container_width=True, hide_index=True)

    # Seleção de Colunas
    cols = df_original.columns.tolist()
    c1, c2, c3 = st.columns([1, 1, 1])
    with c1:
        col_aluno = st.selectbox("Coluna do Aluno:", cols, index=0)
    with c2:
        col_resp = st.selectbox("Coluna da Resposta:", cols, index=1 if len(cols)>1 else 0)
    with c3:
        st.write("")
        st.write("")
        botao_analisar = st.button("🚀 Gerar Relatório de Análise", type="primary", use_container_width=True)

    if botao_analisar:
        if not api_key:
            st.error("⚠️ Insira a API Key na barra lateral.")
        else:
            try:
                # Prepara dados
                dados_envio = []
                for idx, row in df_original.iterrows():
                    dados_envio.append({
                        "id_aluno": str(row[col_aluno]),
                        "texto_resposta": str(row[col_resp])
                    })

                genai.configure(api_key=api_key)
                model = genai.GenerativeModel(modelo)

                with st.spinner("Analisando com IA..."):
                    prompt = f"""
                    Você é um Especialista em Avaliação Educacional.
                    CONTEXTO:
                    Pergunta: {enunciado}
                    Gabarito: {gabarito}

                    TAREFA:
                    Analise as respostas dos alunos abaixo individualmente.

                    DADOS DE ENTRADA:
                    {json.dumps(dados_envio)}

                    SAÍDA OBRIGATÓRIA (JSON ÚNICO):
                    {{
                        "resumo_turma": "Texto corrido com a visão geral da turma e principais dificuldades (clusters).",
                        "plano_intervencao": "Sugestão prática de atividade para a próxima aula baseada nos erros.",
                        "analise_individual": [
                            {{
                                "id_aluno": "ID igual ao da entrada",
                                "categoria_erro_acerto": "Nome curto da categoria (Ex: Confusão de Conceito, Acerto Completo, Vago)",
                                "nivel_bloom": "Lembrar, Entender, Aplicar, Analisar, Avaliar ou Criar",
                                "nivel_proficiencia": "Abaixo do Esperado, Esperado ou Acima do Esperado"
                            }}
                        ]
                    }}
                    """

                    response = model.generate_content(prompt)
                    resultado = json.loads(limpar_json(response.text))

                # RESULTADOS
                st.success("Análise Concluída!")

                st.subheader("📊 Diagnóstico & Intervenção")
                col_res, col_int = st.columns(2)
                with col_res:
                    st.info(f"**Resumo:** {resultado['resumo_turma']}")
                with col_int:
                    st.warning(f"**🍎 Plano de Ação:** {resultado['plano_intervencao']}")

                # Processamento
                df_analise = pd.DataFrame(resultado['analise_individual'])
                df_final = df_original.copy()

                if len(df_final) == len(df_analise):
                    df_final['Categoria'] = df_analise['categoria_erro_acerto'].values
                    df_final['Bloom'] = df_analise['nivel_bloom'].values
                    df_final['Proficiência'] = df_analise['nivel_proficiencia'].values
                else:
                    st.error("Erro de sincronia nos dados.")

                st.divider()

                st.subheader("📈 Indicadores Visuais")
                g1, g2 = st.columns(2)

                with g1:
                    contagem_prof = df_final['Proficiência'].value_counts().reset_index()
                    contagem_prof.columns = ['Nível', 'Qtd']
                    fig_prof = px.pie(contagem_prof, values='Qtd', names='Nível',
                                      title='Nível de Proficiência', hole=0.4,
                                      color_discrete_sequence=px.colors.sequential.RdBu)
                    st.plotly_chart(fig_prof, use_container_width=True)

                with g2:
                    contagem_cat = df_final['Categoria'].value_counts().reset_index()
                    contagem_cat.columns = ['Categoria', 'Qtd']
                    fig_cat = px.bar(contagem_cat, x='Qtd', y='Categoria', orientation='h',
                                     title='Clusters de Respostas', text_auto=True)
                    st.plotly_chart(fig_cat, use_container_width=True)

                st.subheader("📋 Tabela Detalhada")
                st.dataframe(df_final[[col_aluno, col_resp, 'Categoria', 'Bloom', 'Proficiência']], use_container_width=True, hide_index=True)

                csv = df_final.to_csv(index=False).encode('utf-8')
                st.download_button("📥 Baixar Relatório CSV", csv, "analise_auto_code.csv", "text/csv")

            except Exception as e:
                st.error(f"Erro no processamento: {e}")

else:
    st.info("👆 Selecione um arquivo ou digite os dados para começar.")