import streamlit as st
import pandas as pd

st.set_page_config(layout="wide", page_title="Simulador PCCE")

@st.cache_data
def carregar_dados():
    return pd.read_csv('classificacao_pcce_limpa.csv')

df = carregar_dados()

st.title("Simulador de Classificação Dinâmica")
st.markdown("Acompanhe sua posição real aplicando os filtros de escoamento da fila.")

# ==========================================
# 1. BARRA LATERAL
# ==========================================

st.sidebar.image("brasao.png", width=175)

st.sidebar.header("Filtros de Simulação")

remover_sub = st.sidebar.checkbox("Remover Sub Judice", value=False)
remover_gest = st.sidebar.checkbox("Remover Gestantes", value=False)

st.sidebar.markdown("---")

segmento = st.sidebar.selectbox(
    "Isolar Fila por Segmento",
    ["Todos", "Ampla", "Negro", "PcD"],
    help="Selecione sua cota para ver sua posição estritamente dentro dela."
)

# ==========================================
# 2. ETL
# ==========================================
df_simul = df.copy()

# A. Aplicação da Máscara de Exclusão
mascara_exclusao = pd.Series(False, index=df_simul.index)

if remover_sub:
    mascara_exclusao = mascara_exclusao | (df_simul['condicao'].str.lower() == 'sub judice')
if remover_gest:
    mascara_exclusao = mascara_exclusao | (df_simul['taf'].str.lower() == 'gestante')

df_simul = df_simul[~mascara_exclusao].reset_index(drop=True)

# B. Motor de Alocação (Cascata de Vagas)
VAGAS_AC = 375
VAGAS_NEGRO = 100
VAGAS_PCD = 25

CR_AC = 187
CR_NEGRO = 50
CR_PCD = 13

df_simul['status_vaga'] = "Excedente"
ocupados_ac = 0
ocupados_negro = 0
ocupados_pcd = 0
cr_ocupados_ac = 0
cr_ocupados_negro = 0
cr_ocupados_pcd = 0

for i, row in df_simul.iterrows():
    seg = str(row['segmento'])
    
    # 1º Imediatas Ampla
    if ocupados_ac < VAGAS_AC:
        ocupados_ac += 1
        if "Ampla" in seg:
            df_simul.at[i, 'status_vaga'] = "Ampla (Imediata)"
        else:
            df_simul.at[i, 'status_vaga'] = f"{seg} (Imediata na Ampla)"
        continue

    # 2º Imediatas Cotas
    if "PcD" in seg and ocupados_pcd < VAGAS_PCD:
        ocupados_pcd += 1
        df_simul.at[i, 'status_vaga'] = "PcD (Imediata Reservada)"
        continue
    
    if "Negro" in seg and ocupados_negro < VAGAS_NEGRO:
        ocupados_negro += 1
        df_simul.at[i, 'status_vaga'] = "Negro (Imediata Reservada)"
        continue

    # 3º CR Ampla
    if cr_ocupados_ac < CR_AC:
        cr_ocupados_ac += 1
        if "Ampla" in seg:
            df_simul.at[i, 'status_vaga'] = "CR Ampla"
        else:
            df_simul.at[i, 'status_vaga'] = f"CR {seg} (Vaga de Ampla)"
        continue

    # 4º CR Cotas
    if "PcD" in seg and cr_ocupados_pcd < CR_PCD:
        cr_ocupados_pcd += 1
        df_simul.at[i, 'status_vaga'] = "CR PcD (Reservada)"
        continue
    
    if "Negro" in seg and cr_ocupados_negro < CR_NEGRO:
        cr_ocupados_negro += 1
        df_simul.at[i, 'status_vaga'] = "CR Negro (Reservada)"
        continue

# C. Isolamento de Segmento Visual
if segmento == "Ampla":
    df_simul = df_simul[
        (df_simul['status_vaga'].str.contains("Ampla", case=False, na=False)) |
        ((df_simul['status_vaga'] == "Excedente") & (df_simul['segmento'].str.contains("Ampla")))
    ]

elif segmento == "Negro":
    df_simul = df_simul[
        (df_simul['status_vaga'].str.contains("Negro (Imediata Reservada)", regex=False)) |
        (df_simul['status_vaga'].str.contains("CR Negro (Reservada)", regex=False)) |
        ((df_simul['status_vaga'] == "Excedente") & (df_simul['segmento'].str.contains("Negro")))
    ]

elif segmento == "PcD":
    df_simul = df_simul[
        (df_simul['status_vaga'].str.contains("PcD (Imediata Reservada)", regex=False)) |
        (df_simul['status_vaga'].str.contains("CR PcD (Reservada)", regex=False)) |
        ((df_simul['status_vaga'] == "Excedente") & (df_simul['segmento'].str.contains("PcD")))
    ]

# D. Recálculo Matemático da Posição
df_simul = df_simul.reset_index(drop=True)
df_simul['posicao_simulada'] = df_simul.index + 1

# ==========================================
# 3. INTERFACE PRINCIPAL
# ==========================================
busca_nome = st.text_input("🔍 Digite seu nome (ou parte dele) para rastrear sua posição:")

colunas_visiveis = ['posicao_simulada', 'class_geral', 'nome', 'condicao', 'segmento', 'status_vaga', 'taf', 'nota_total']

if busca_nome:
    resultado = df_simul[df_simul['nome'].str.contains(busca_nome, case=False, na=False)]
    
    if not resultado.empty:
        st.success("🎯 Candidato localizado no cenário atual!")
        st.dataframe(resultado[colunas_visiveis], use_container_width=True, hide_index=True)
    else:
        st.error("Candidato não encontrado. Ele pode ter sido cortado pelos filtros laterais ou o nome está incorreto.")

st.markdown("---")
st.subheader("Fila de Convocação (Resultado do Cenário)")
st.caption(f"Exibindo {len(df_simul)} candidatos na matriz atual.")

st.dataframe(df_simul[colunas_visiveis], use_container_width=True, hide_index=True)