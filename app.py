"""
Controladoria Jurídica - SEMANA 1 EM PROGRESSO
PASSO 1: Cards com cores dinâmicas ✅
PASSO 2: Visão Cards Hierárquica ✅
PASSO 3: Modal com Ficha Integral do Cliente (3 abas) ✅
PASSO 4: Tabela de Auditoria - EM CONSTRUÇÃO
PASSO 5: Ações rápidas dentro do Modal - EM CONSTRUÇÃO
PASSO 6: Visão Calendário/Agenda - EM CONSTRUÇÃO
"""
# ============================================
# CONTROLADORIA JURÍDICA - SISTEMA DE PRAZOS
# Versão: 4.0 - SEMANA 1 EM PROGRESSO - 28/09/2026
# PASSOS IMPLEMENTADOS: 1, 2, 3
# ============================================

from __future__ import annotations

import datetime as dt
import hmac
import os
import re
import uuid
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import streamlit as st
from supabase import Client, create_client

# ===== CONFIG =====
_icone = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icone.png")
st.set_page_config(page_title="Controladoria Jurídica", page_icon=_icone if os.path.exists(_icone) else "⚖️", layout="wide")

TZ = ZoneInfo("America/Sao_Paulo")
TABELA_PRAZOS = "prazos"
TABELA_PROCESSOS = "processos"
TABELA_AUDIENCIAS = "audiencias"
TABELA_PERICIAS = "pericias"
TABELA_DEFESAS = "defesas"

# Advogados responsáveis. Cada escritório pode definir os seus no Streamlit
# (Settings → Secrets), com uma linha assim:  RESPONSAVEIS = ["Dr. Fulano", "Dra. Beltrana"]
# Se não definir, usa a lista abaixo.
RESPONSAVEIS_PADRAO = ["Dr. Gilnei", "Dra. Jéssica"]
try:
    RESPONSAVEIS = [str(n).strip() for n in st.secrets.get("RESPONSAVEIS", RESPONSAVEIS_PADRAO) if str(n).strip()]
except Exception:
    RESPONSAVEIS = list(RESPONSAVEIS_PADRAO)
if not RESPONSAVEIS:
    RESPONSAVEIS = list(RESPONSAVEIS_PADRAO)
TIPOS = ["Prazo Processual", "Data Fatal", "Tarefa Operacional", "Admin"]
PRIORIDADES = ["Baixa", "Normal", "Alta"]
ORDEM_PRIORIDADE = {"Alta": 0, "Normal": 1, "Baixa": 2}

# ===== FASES DO PROCESSO =====
FASES_PROCESSO = [
    "Fase de Conhecimento",
    "Fase de Cumprimento de Sentença",
    "Fase de Recursos",
    "Fase de Execução",
]

FAIXAS = {
    "Vencido": "🔴 Vencido",
    "Hoje": "🟠 Vence hoje",
    "Até 3 dias": "🟡 Até 3 dias",
    "Até 7 dias": "🔵 Até 7 dias",
    "Futuro": "🟢 Mais de 7 dias",
    "Concluído": "✅ Concluído",
}

FERIADOS = np.array([
    # 2026
    "2026-01-01", "2026-02-16", "2026-02-17", "2026-04-03", "2026-04-21",
    "2026-05-01", "2026-06-04", "2026-09-07", "2026-10-12", "2026-11-02",
    "2026-11-15", "2026-11-20", "2026-12-25",
    # 2027
    "2027-01-01", "2027-02-08", "2027-02-09", "2027-03-26", "2027-04-21",
    "2027-05-01", "2027-06-03", "2027-09-07", "2027-10-12", "2027-11-02",
    "2027-11-15", "2027-11-20", "2027-12-25",
    # 2028
    "2028-01-01", "2028-02-28", "2028-03-01", "2028-04-14", "2028-04-21",
    "2028-05-01", "2028-05-30", "2028-09-07", "2028-10-12", "2028-11-02",
    "2028-11-15", "2028-11-20", "2028-12-25",
    # Recesso Forense (20/12 a 20/01 - Art. 220 CPC)
    "2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31",
    "2027-01-04", "2027-01-05", "2027-01-06", "2027-01-07", "2027-01-08", "2027-01-11", "2027-01-12", "2027-01-13", "2027-01-14", "2027-01-15", "2027-01-18", "2027-01-19", "2027-01-20",
    "2028-12-20", "2028-12-21", "2028-12-22", "2028-12-23", "2028-12-24", "2028-12-28", "2028-12-29", "2028-12-30", "2028-12-31",
    "2029-01-04", "2029-01-05", "2029-01-06", "2029-01-07", "2029-01-08", "2029-01-11", "2029-01-12", "2029-01-13", "2029-01-14", "2029-01-15", "2029-01-18", "2029-01-19", "2029-01-20",
    # Feriados Estaduais RS
    "2026-09-20", "2027-09-20", "2028-09-20",
], dtype="datetime64[D]")

COLUNAS_PRAZOS = [
    "id", "created_at", "tipo", "titulo", "processo", "cliente", "responsavel",
    "fase",  # ✨ NOVO: Fase do processo
    "data_fatal", "data_interna", "prioridade", "descricao", "concluido", "concluido_em",
    "arquivado",
]

COLUNAS_PROCESSOS = ["id", "created_at", "numero", "cliente", "parte_contraria", "descricao", "fase", "ativo", "papel_cliente", "papel_parte", "area", "procedimento", "pedidos"]
AREAS_PROCESSO = ["Trabalhista", "Previdenciário", "Cível", "Criminal", "Tributário", "Outra"]
PROCEDIMENTOS_PROCESSO = ["Ordinário", "Sumaríssimo", "Execução", "Recurso", "Cautelar", "Outro"]
PEDIDOS_COMUNS = ["Horas extras", "Insalubridade", "Periculosidade", "Verbas rescisórias", "FGTS", "Dano moral", "Adicional noturno", "Equiparação salarial", "Vínculo de emprego", "Aviso prévio", "Férias", "13º salário", "Acúmulo de função"]

COLUNAS_AUDIENCIAS = [
    "id", "created_at", "processo", "autor", "reu", "sala", "data_audiencia",
    "hora_inicio", "hora_termino", "formato", "tipo", "status", "observacoes", "responsavel"
]

FORMATOS_AUDIENCIA = ["Presencial", "Virtual"]
TIPOS_AUDIENCIA = [
    # Justiça do Trabalho
    "Audiência Una",
    "Audiência Inicial",
    "Audiência de Instrução",
    # Direito Cível / CPC
    "Audiência de Conciliação ou Mediação",
    "Audiência de Instrução e Julgamento (AIJ)",
    "Audiência de Saneamento",
    "Audiência de Justificação",
    "Outra",
]
# Papéis das partes no processo (cliente e parte adversária)
PAPEIS_PROCESSO = ["Autor", "Réu", "Reclamante", "Reclamada", "Agravante", "Agravado", "Embargante", "Embargado"]
STATUS_AUDIENCIA = ["Agendada", "Realizada", "Adiada"]
MOTIVOS_ADIAMENTO = ["Adiada pelo juízo", "Erro de lançamento pela parte"]
def _com_motivo(observacoes, motivo: str) -> str:
    """Coloca o motivo no início das observações, substituindo um motivo anterior."""
    texto = re.sub(r"^\[[^\]]*\]\s*", "", str(observacoes or "")).strip()
    return f"[{motivo}] {texto}".strip()


COLUNAS_PERICIAS = [
    "id", "created_at", "processo", "cliente", "tipo_pericia", "descricao_laudo",
    "data_requisicao", "data_prazo", "data_conclusao", "status", "perito_responsavel", "observacoes", "responsavel"
]

TIPOS_PERICIA = ["Contábil", "Médica", "Técnica", "Engenharia", "Psicológica", "Ambiental", "Outra"]
STATUS_PERICIA = ["Requisitada", "Em andamento", "Concluída", "Cancelada", "Adiada"]
COLUNAS_DEFESAS = [
    "id", "created_at", "processo", "cliente", "parte_contraria", "tipo_defesa", "descricao",
    "responsavel", "data_prazo", "data_protocolo", "status", "observacoes",
]
TIPOS_DEFESA = ["Contestação", "Impugnação", "Embargos de Declaração", "Recurso", "Contrarrazões", "Manifestação", "Outra"]
STATUS_DEFESA = ["A fazer", "Protocolada", "Cancelada"]

# ===== ATALHOS DE TÍTULO (lista que aparece na busca do "Novo Prazo") =====
ATALHOS = {
    "RECL-TRAB": "Reclamação Trabalhista (Inicial)",
    "CONT-TRAB": "Contestação Trabalhista",
    "CONT-CIV": "Contestação Cível",
    "RECONV": "Reconvenção",
    "REPLICA": "Réplica",
    "EMB-EXEC": "Embargos à Execução",
    "ADJUD-COMP": "Adjudicação Compulsória",
    "USUCAPIÃO": "Ação de Usucapião",
    "INVENTÁRIO": "Ação de Inventário e Partilha",
    "MANIF-LAUDO": "Manifestação sobre Laudo Pericial",
    "SPEC-PROV": "Especificação de Provas",
    "AUD-INICIAL": "Audiência Trabalhista (Inicial / Una)",
    "AUD-INSTR": "Audiência de Instrução",
    "AUD-CONC": "Audiência de Conciliação / Mediação (Art. 334 CPC)",
    "RAZ-FIN": "Razões Finais (Memoriais)",
    "IMP-JUST": "Impugnação à Justiça Gratuita",
    "IMP-VAL": "Impugnação ao Valor da Causa",
    "IMP-CUMP": "Impugnação ao Cumprimento de Sentença",
    "CALC-LIQ": "Manifestação sobre Cálculos de Liquidação",
    "IMP-CALC-879": "Impugnação de Cálculos (Art. 879, § 2º CLT)",
    "APELAÇÃO": "Apelação Cível",
    "CONTR-APEL": "Contrarrazões de Apelação",
    "REC-ORD": "Recurso Ordinário (RO)",
    "CONTR-RO": "Contrarrazões ao Recurso Ordinário (RO)",
    "REC-REV": "Recurso de Revista (RR)",
    "CONTR-RR": "Contrarrazões ao Recurso de Revista (RR)",
    "AG-INSTR": "Agravo de Instrumento",
    "CONTR-AG-INSTR": "Contrarrazões ao Agravo de Instrumento",
    "AG-PET": "Agravo de Petição (Fase de Execução)",
    "AG-INT": "Agravo Interno",
    "CONTR-AG-INT": "Contrarrazões ao Agravo Interno",
    "EMB-DECL": "Embargos de Declaração",
    "EMB-DECL-TRAB": "Embargos de Declaração Trabalhista",
    "RECURSO-ESP": "Recurso Especial (REsp)",
    "RECURSO-EXT": "Recurso Extraordinário (RExt)",
}

# Títulos usados só pelo "Colar Despacho" quando a peça não está na lista acima
TITULOS_EXTRAS_DESPACHO = {
    # Recursos Trabalhistas
    "CONTR-REC-REVISTA": "Contrarrazões ao Recurso de Revista",
    "CONTR-RO": "Contrarrazões ao Recurso Ordinário",
    "CONTR-AGRAVO": "Contrarrazões ao Agravo",
    "CONTR-EMB": "Contrarrazões aos Embargos",

    # Processual
    "CONTR-AG": "Contraminuta de Agravo",
    "EMEND-INI": "Emenda à Petição Inicial",
    "ROL-TEST": "Rol de Testemunhas",
    "QUESITOS": "Quesitos para Perícia",
    "MANIF-LAUDO": "Manifestação sobre Laudo Pericial",

    # Cálculos
    "IMP-CALC": "Impugnação aos Cálculos",
    "CALC-LIQ": "Manifestação sobre Cálculos de Liquidação",

    # Documentos e Bens
    "CONTR-DOC": "Manifestação sobre Documentos",
    "INDIC-BENS": "Indicação de Bens",

    # Cumprimento e Execução
    "CUMP-SENT": "Cumprimento de Sentença",
    "IMP-CUMP": "Impugnação ao Cumprimento",
    "REQUISICAO-RPV": "Requisição de Pequeno Valor (RPV)",

    # Acordos
    "ACORDO": "Termo de Acordo",
    "CONTR-ACORDO": "Contrarrazões ao Acordo",

    # Razões e Memoriais
    "RAZ-FIN": "Razões Finais (Memoriais)",
    "CONTR-RAZ-FIN": "Contrarrazões às Razões Finais",

    # Audiências
    "TERMO-AUD": "Data de Audiência",
    "CONTR-AUDIENCIA": "Manifestação sobre Audiência",

    # Sentença
    "SENTENCA": "Sentença",

    # Genérico
    "ALVARA": "Expedição de Alvará",
    "PED-SUSP": "Pedido de Suspensão",
    "PET-JUNT": "Petição de Juntada",
    "MANIF": "Manifestação",
}

def hoje() -> dt.date:
    return dt.datetime.now(TZ).date()

def init_estado() -> None:
    st.session_state.setdefault("form_v", 0)
    st.session_state.setdefault("editor_v", 0)
    st.session_state.setdefault("aviso", None)
    st.session_state.setdefault("modal_aberta", False)
    st.session_state.setdefault("id_modal", None)
    st.session_state.setdefault("modo_modal", None)
    st.session_state.setdefault("sel_prazo_idx", 0)
    st.session_state.setdefault("aba_selecionada", "🏠 Início")
    # Controle para recolher a barra lateral só uma vez por cliente selecionado
    st.session_state.setdefault("sidebar_recolhida_para", None)
    # ===== PASSO 4 E 5: FILTROS POR RESPONSÁVEL =====
    st.session_state.setdefault("filtro_tab1", "Todos")
    st.session_state.setdefault("filtro_tab2", "Todos")
    st.session_state.setdefault("filtro_gerenciar", "Todos")

def acesso_liberado() -> bool:
    senha_correta = st.secrets.get("APP_PASSWORD")

    if not senha_correta:
        st.title("⚖️ Controladoria Jurídica")
        st.error("🔴 ERRO: APP_PASSWORD não configurada em .streamlit/secrets.toml")
        st.info("Configure a senha no arquivo secrets.toml e redeploy o app.")
        st.stop()

    if st.session_state.get("autenticado"):
        return True

    _logo = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png")
    if os.path.exists(_logo):
        _c1, _c2 = st.columns([2, 5], vertical_alignment="center")
        with _c1:
            st.image(_logo, width=280)
        with _c2:
            st.title("Controladoria Jurídica")
    else:
        st.title("⚖️ Controladoria Jurídica")
    with st.form("login"):
        senha = st.text_input("Senha de acesso", type="password")
        if st.form_submit_button("Entrar", type="primary"):
            if hmac.compare_digest(senha.encode(), senha_correta.encode()):
                st.session_state.autenticado = True
                st.rerun()
            st.error("Senha incorreta.")
    return False

@st.cache_resource
def supabase() -> Client:
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])


# =====================================================================
# 🎨 APARÊNCIA: cada escritório escolhe as cores do seu sistema
# As cores ficam salvas no banco (tabela "configuracoes"), então valem
# para todas as pessoas do escritório, em qualquer computador ou celular.
# =====================================================================
TABELA_CONFIG = "configuracoes"

TEMAS_PRONTOS = {
    "Escuro (padrão)":  {"fundo": "#0E1117", "cartoes": "#262730", "texto": "#FAFAFA", "destaque": "#FF4B4B", "lateral": "#262730"},
    "Claro":            {"fundo": "#FFFFFF", "cartoes": "#F0F2F6", "texto": "#31333F", "destaque": "#FF4B4B", "lateral": "#F0F2F6"},
    "Azul jurídico":    {"fundo": "#F4F7FC", "cartoes": "#E3EAF5", "texto": "#0F1F3D", "destaque": "#1F3A68", "lateral": "#1F3A68"},
    "Azul e dourado":   {"fundo": "#0F1F3D", "cartoes": "#1B2F57", "texto": "#F5F1E6", "destaque": "#C9A227", "lateral": "#0A1630"},
    "Verde":            {"fundo": "#F5FAF6", "cartoes": "#E1EFE4", "texto": "#14301D", "destaque": "#2E7D4F", "lateral": "#1F4D33"},
    "Vinho":            {"fundo": "#FBF7F7", "cartoes": "#F1E4E6", "texto": "#3A1219", "destaque": "#7B1E2E", "lateral": "#5A1522"},
    "Grafite":          {"fundo": "#1E1F22", "cartoes": "#2B2D31", "texto": "#E8E8E8", "destaque": "#4F8CFF", "lateral": "#17181A"},
}
TEMA_PADRAO = "Escuro (padrão)"
NOMES_CORES = {
    "fundo": "Fundo da tela",
    "cartoes": "Campos e cartões",
    "texto": "Texto",
    "destaque": "Botões e destaques",
    "lateral": "Barra lateral",
}


def _luminancia(cor_hex: str) -> float:
    cor_hex = cor_hex.lstrip("#")
    canais = [int(cor_hex[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canais]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contraste(cor1: str, cor2: str) -> float:
    l1, l2 = sorted((_luminancia(cor1), _luminancia(cor2)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def _misturar(cor1: str, cor2: str, peso: float) -> str:
    """Mistura duas cores (peso = quanto da cor2)."""
    a = [int(cor1.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(cor2.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(x + (y - x) * peso):02X}" for x, y in zip(a, b))


def _cor_legivel_sobre(fundo: str) -> str:
    """Branco ou quase-preto, o que for mais legível sobre o fundo."""
    return "#FAFAFA" if _contraste(fundo, "#FAFAFA") >= _contraste(fundo, "#1A1A1A") else "#1A1A1A"


@st.cache_data(ttl=300, show_spinner=False)
def carregar_tema() -> dict:
    """Lê as cores do escritório no banco. Se não houver, usa o padrão."""
    try:
        resp = supabase().table(TABELA_CONFIG).select("*").eq("chave", "tema").execute()
        if resp.data:
            valor = resp.data[0]["valor"] or {}
            if all(k in valor for k in NOMES_CORES):
                return {k: str(valor[k]).upper() for k in NOMES_CORES}
    except Exception:
        pass
    return dict(TEMAS_PRONTOS[TEMA_PADRAO])


def salvar_tema(tema: dict) -> str | None:
    """Grava as cores no banco. Devolve uma mensagem de erro, ou None se deu certo."""
    try:
        supabase().table(TABELA_CONFIG).upsert(
            {"chave": "tema", "valor": tema, "atualizado_em": dt.datetime.now(TZ).isoformat()}
        ).execute()
        carregar_tema.clear()
        return None
    except Exception as exc:
        if "configuracoes" in str(exc) or "does not exist" in str(exc) or "PGRST205" in str(exc):
            return "A tabela de configurações ainda não existe no banco de dados. Ela é criada pelo arquivo supabase_schema.sql."
        return f"Não foi possível salvar: {exc}"


@st.cache_resource
def _tema_em_uso() -> dict:
    return {}


def aplicar_tema(tema: dict) -> None:
    """Aplica as cores ao sistema inteiro (telas, tabelas, campos e barra lateral)."""
    lateral = tema["lateral"]
    texto_lateral = _cor_legivel_sobre(lateral)
    opcoes = {
        "base": "dark" if _luminancia(tema["fundo"]) < 0.4 else "light",
        "primaryColor": tema["destaque"],
        "backgroundColor": tema["fundo"],
        "secondaryBackgroundColor": tema["cartoes"],
        "textColor": tema["texto"],
        "sidebar.backgroundColor": lateral,
        "sidebar.textColor": texto_lateral,
        "sidebar.secondaryBackgroundColor": _misturar(lateral, texto_lateral, 0.12),
        "sidebar.primaryColor": tema["destaque"] if _contraste(tema["destaque"], lateral) >= 2 else _misturar(tema["destaque"], texto_lateral, 0.45),
    }
    em_uso = _tema_em_uso()
    if em_uso == opcoes:
        return
    for chave, valor in opcoes.items():
        st._config.set_option(f"theme.{chave}", valor)
    em_uso.clear()
    em_uso.update(opcoes)
    st.rerun()  # recarrega a tela uma vez para as novas cores aparecerem


def _previa_tema(tema: dict) -> None:
    lateral, texto_lateral = tema["lateral"], _cor_legivel_sobre(tema["lateral"])
    texto_botao = _cor_legivel_sobre(tema["destaque"])
    st.markdown(
        f"""
        <div style="display:flex;border-radius:8px;overflow:hidden;border:1px solid #8884;font-size:11px;height:92px">
          <div style="background:{lateral};color:{texto_lateral};width:34%;padding:8px;font-weight:600">⚖️ Menu</div>
          <div style="background:{tema['fundo']};color:{tema['texto']};flex:1;padding:8px">
            <div style="font-weight:700;margin-bottom:6px">Controladoria</div>
            <div style="background:{tema['cartoes']};border-radius:4px;padding:3px 6px;margin-bottom:6px">Campo / cartão</div>
            <span style="background:{tema['destaque']};color:{texto_botao};border-radius:4px;padding:2px 8px">Botão</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def painel_aparencia() -> None:
    """Painel na barra lateral para o escritório escolher as cores."""
    atual = carregar_tema()
    with st.expander("🎨 Aparência do sistema"):
        nome_atual = next((n for n, t in TEMAS_PRONTOS.items() if t == atual), "Personalizado")
        opcoes = list(TEMAS_PRONTOS) + ["Personalizado"]
        escolha = st.selectbox("Tema", opcoes, index=opcoes.index(nome_atual), key="tema_escolha")

        base = atual if escolha == "Personalizado" else TEMAS_PRONTOS[escolha]
        novo = dict(base)
        if escolha == "Personalizado":
            st.caption("Clique em cada quadrado para escolher a cor:")
            for chave, rotulo in NOMES_CORES.items():
                novo[chave] = st.color_picker(rotulo, value=base[chave], key=f"cor_{chave}").upper()

        st.caption("Prévia:")
        _previa_tema(novo)

        if _contraste(novo["texto"], novo["fundo"]) < 4.5 or _contraste(novo["texto"], novo["cartoes"]) < 3:
            st.warning("⚠️ O texto vai ficar difícil de ler com essas cores. Escolha um texto mais claro ou mais escuro.")

        if novo != atual:
            if st.button("💾 Aplicar para todo o escritório", type="primary", key="tema_salvar", use_container_width=True):
                erro = salvar_tema(novo)
                if erro:
                    st.error(erro)
                else:
                    st.session_state.aviso = "🎨 Cores do escritório atualizadas!"
                    st.rerun()
        else:
            st.caption("✅ Estas são as cores em uso.")

def _ts_seguro(v):
    """Converte um valor do Supabase (texto ISO ou None) em Timestamp UTC, ou NaT."""
    if v is None or (isinstance(v, float) and pd.isna(v)) or (isinstance(v, str) and not v.strip()):
        return pd.NaT
    try:
        return pd.Timestamp(v).tz_convert("UTC") if pd.Timestamp(v).tzinfo else pd.Timestamp(v).tz_localize("UTC")
    except Exception:
        return pd.NaT


@st.cache_data(ttl=60, show_spinner="Carregando prazos…")
def carregar_prazos() -> pd.DataFrame:
    resp = supabase().table(TABELA_PRAZOS).select("*").order("data_fatal").execute()
    df = pd.DataFrame(resp.data, columns=COLUNAS_PRAZOS)
    for col in ("data_fatal", "data_interna"):
        df[col] = pd.to_datetime(df[col], errors="coerce").dt.date

    # Garantir que concluido_em seja datetime (leitura linha a linha, sem inferência de tipo)
    df["concluido_em"] = pd.Series(
        [_ts_seguro(v) for v in df["concluido_em"].tolist()], index=df.index, dtype="datetime64[ns, UTC]"
    )

    df["concluido"] = df["concluido"].fillna(False).astype(bool)
    df["arquivado"] = df["arquivado"].fillna(False).astype(bool)
    return df

@st.cache_data(ttl=60, show_spinner="Carregando processos…")
def carregar_processos() -> pd.DataFrame:
    resp = supabase().table(TABELA_PROCESSOS).select("*").order("numero").execute()
    df = pd.DataFrame(resp.data, columns=COLUNAS_PROCESSOS)
    df["ativo"] = df["ativo"].fillna(True).astype(bool)
    return df

@st.cache_data(ttl=60, show_spinner="Carregando audiências…")
def carregar_audiencias() -> pd.DataFrame:
    try:
        resp = supabase().table(TABELA_AUDIENCIAS).select("*").order("data_audiencia").execute()
        if not resp.data:
            return pd.DataFrame(columns=COLUNAS_AUDIENCIAS)
        df = pd.DataFrame(resp.data, columns=COLUNAS_AUDIENCIAS)
        df["data_audiencia"] = pd.to_datetime(df["data_audiencia"], errors="coerce").dt.date

        # Autor e Réu seguem sempre o cadastro do processo: corrigir o processo corrige as audiências
        processos = carregar_processos()
        if not processos.empty and "processo" in df.columns:
            proc_unicos = processos.drop_duplicates(subset=["numero"], keep="first")
            mapa_autor = dict(zip(proc_unicos["numero"], proc_unicos["cliente"]))
            mapa_reu = dict(zip(proc_unicos["numero"], proc_unicos["parte_contraria"]))
            df["autor"] = [mapa_autor.get(p, a) if pd.notna(p) and p in mapa_autor else a
                           for p, a in zip(df["processo"], df["autor"])]
            df["reu"] = [mapa_reu.get(p, r) if pd.notna(p) and p in mapa_reu else r
                         for p, r in zip(df["processo"], df["reu"])]
        return df
    except Exception as e:
        st.error(f"Erro ao carregar audiências: {e}")
        return pd.DataFrame(columns=COLUNAS_AUDIENCIAS)

@st.cache_data(ttl=300)
def carregar_pericias() -> pd.DataFrame:
    try:
        resp = supabase().table(TABELA_PERICIAS).select("*").order("data_prazo").execute()
        if not resp.data:
            return pd.DataFrame(columns=COLUNAS_PERICIAS)
        df = pd.DataFrame(resp.data, columns=COLUNAS_PERICIAS)
        df["data_requisicao"] = pd.to_datetime(df["data_requisicao"], errors="coerce").dt.date
        df["data_prazo"] = pd.to_datetime(df["data_prazo"], errors="coerce").dt.date
        df["data_conclusao"] = pd.to_datetime(df["data_conclusao"], errors="coerce").dt.date
        return df
    except Exception as e:
        st.warning(f"Tabela de perícias não encontrada. Execute o schema no Supabase.")
        return pd.DataFrame(columns=COLUNAS_PERICIAS)

def inserir_prazo(registro: dict) -> None:
    supabase().table(TABELA_PRAZOS).insert(registro).execute()
    carregar_prazos.clear()

def inserir_processo(registro: dict) -> None:
    supabase().table(TABELA_PROCESSOS).insert(registro).execute()
    carregar_processos.clear()

def atualizar_fase_processo(numero_processo: str, nova_fase: str) -> None:
    """✨ NOVO: Atualiza a fase do processo quando um prazo é criado."""
    try:
        supabase().table(TABELA_PROCESSOS).update({"fase": nova_fase}).eq("numero", numero_processo).execute()
        carregar_processos.clear()
        print(f"✅ Fase do processo {numero_processo} atualizada para: {nova_fase}")
    except Exception as e:
        print(f"❌ Erro ao atualizar fase: {e}")

def atualizar_campos(atualizacoes: dict[int, dict]) -> None:
    for id_prazo, campos in atualizacoes.items():
        if campos:
            print(f"\n{'='*70}")
            print(f"[ATUALIZAR] ID={id_prazo}")
            print(f"[CAMPOS_ENVIADOS] {campos}")
            print(f"[TIPO_CONCLUIDO] {type(campos.get('concluido'))}")
            print(f"[TIPO_CONCLUIDO_EM] {type(campos.get('concluido_em'))}")
            try:
                resp = supabase().table(TABELA_PRAZOS).update(campos).eq("id", id_prazo).execute()
                print(f"[SUPABASE_OK] {len(resp.data)} registros atualizados")
                if resp.data:
                    print(f"[RETORNO] {resp.data[0]}")

                # Verificar o que foi salvo
                import time
                time.sleep(0.5)
                verificar = supabase().table(TABELA_PRAZOS).select("id, concluido, concluido_em, titulo").eq("id", id_prazo).execute()
                if verificar.data:
                    rec = verificar.data[0]
                    print(f"[VERIFICAÇÃO_OK]")
                    print(f"  - ID: {rec.get('id')}")
                    print(f"  - Título: {rec.get('titulo')}")
                    print(f"  - Concluído: {rec.get('concluido')} (type: {type(rec.get('concluido'))})")
                    print(f"  - Concluído Em: {rec.get('concluido_em')} (type: {type(rec.get('concluido_em'))})")
                else:
                    print(f"[ERRO] ID={id_prazo} não encontrado após atualizar!")
            except Exception as e:
                print(f"[ERRO_EXECUÇÃO] {e}")
                import traceback
                traceback.print_exc()
            print(f"{'='*70}\n")
    carregar_prazos.clear()

def atualizar_prazo(id_prazo: int, campos: dict) -> None:
    """
    Atualiza um prazo específico no Supabase com tratamento de erro robusto.

    Args:
        id_prazo: ID do prazo a atualizar
        campos: Dicionário com os campos a atualizar
    """
    if not campos:
        return

    try:
        # Campos válidos para prazos
        campos_validos = {"titulo", "descricao", "processo", "data_interna",
                         "data_fatal", "responsavel", "prioridade", "cliente", "concluido", "concluido_em", "arquivado"}
        campos_filtrados = {k: v for k, v in campos.items() if k in campos_validos}

        if not campos_filtrados:
            st.warning("⚠️ Nenhum campo válido para atualizar!")
            return

        print(f"[DEBUG] Atualizando prazo ID={id_prazo} com campos: {campos_filtrados}")

        response = supabase().table(TABELA_PRAZOS).update(campos_filtrados).eq("id", id_prazo).execute()

        print(f"[DEBUG] Response: {response}")

    except Exception as e:
        print(f"[ERRO] Erro ao atualizar prazo: {e}")
        import traceback
        traceback.print_exc()
        st.error(f"❌ Erro ao atualizar prazo: {str(e)}")
        raise
    finally:
        carregar_prazos.clear()

def excluir_processo(id_processo: int, numero: str = None, apagar_prazos: bool = False) -> None:
    """Exclui um processo. Se apagar_prazos=True, apaga também os prazos com o mesmo número."""
    if apagar_prazos and numero:
        supabase().table(TABELA_PRAZOS).delete().eq("processo", numero).execute()
    supabase().table(TABELA_PROCESSOS).delete().eq("id", id_processo).execute()
    carregar_processos.clear()
    carregar_prazos.clear()

def atualizar_processo(id_processo: int, campos: dict) -> None:
    """
    Atualiza um processo específico no Supabase com tratamento de erro robusto.

    Args:
        id_processo: ID do processo a atualizar
        campos: Dicionário com os campos a atualizar
                Campos válidos: cliente, parte_contraria, descricao, fase, ativo
    """
    if not campos:
        return

    try:
        # Validar campos conhecidos
        campos_validos = {"cliente", "parte_contraria", "descricao", "fase", "ativo", "papel_cliente", "papel_parte"}
        campos_filtrados = {k: v for k, v in campos.items() if k in campos_validos}

        if not campos_filtrados:
            st.warning("⚠️ Nenhum campo válido para atualizar!")
            return

        # Debug: mostrar o que será atualizado
        print(f"[DEBUG] Atualizando processo ID={id_processo} com campos: {campos_filtrados}")

        response = supabase().table(TABELA_PROCESSOS).update(campos_filtrados).eq("id", id_processo).execute()

        print(f"[DEBUG] Response: {response}")

    except Exception as e:
        print(f"[ERRO] Erro ao atualizar processo: {e}")
        import traceback
        traceback.print_exc()
        st.error(f"❌ Erro ao atualizar processo: {str(e)}")
        raise
    finally:
        carregar_processos.clear()

def arquivar_prazo(id_prazo: int) -> None:
    supabase().table(TABELA_PRAZOS).update({"arquivado": True}).eq("id", id_prazo).execute()
    carregar_prazos.clear()

def excluir_prazo(id_prazo: int) -> None:
    supabase().table(TABELA_PRAZOS).delete().eq("id", id_prazo).execute()
    carregar_prazos.clear()

def concluir_prazo_agora(id_prazo: int) -> bool:
    """
    Marca um prazo como concluído com a data/hora ATUAL.
    Retorna True se sucesso, False se falhou.

    ESTRATÉGIA APRIMORADA:
    1. Tenta usar NOW()::timestamp at time zone no SQL (deixa o DB computar)
    2. Tenta via RPC se disponível
    3. Fallback para formatos múltiplos via ORM
    """
    import time

    print(f"\n{'='*80}")
    print(f"[CONCLUIR_PRAZO] Iniciando conclusão do prazo ID={id_prazo}")

    agora = dt.datetime.now(TZ)
    print(f"[TIMESTAMP] Data/Hora agora: {agora}")
    print(f"[TIMEZONE] Timezone do sistema: {TZ}")

    sucesso = False

    # =========================================================================
    # MÉTODO 1: SQL RAW com NOW() - Deixa o database calcular a data/hora
    # =========================================================================
    print(f"\n{'─'*80}")
    print(f"[MÉTODO 1] SQL RAW com NOW() do database")
    print(f"{'─'*80}")
    try:
        # Usar SQL direto para evitar problemas de serialização Python/JSON
        sql_query = f"""
        UPDATE {TABELA_PRAZOS}
        SET concluido = true,
            concluido_em = NOW() AT TIME ZONE 'America/Sao_Paulo'
        WHERE id = {id_prazo}
        RETURNING id, concluido, concluido_em;
        """
        print(f"Executando SQL: {sql_query}")

        result = supabase().postgrest.rpc(
            'exec_sql',
            {'query': sql_query}
        ).execute()

        print(f"Resultado RPC: {result}")
        time.sleep(0.5)

        # Verificar
        verificar = supabase().table(TABELA_PRAZOS).select(
            "id, concluido, concluido_em"
        ).eq("id", id_prazo).execute()

        if verificar.data:
            rec = verificar.data[0]
            data_salva = rec.get('concluido_em')
            print(f"[VERIFICAÇÃO] concluido_em = {data_salva}")
            if data_salva:
                print(f"✅ [SUCESSO] Método 1 funcionou!")
                sucesso = True

    except Exception as e:
        print(f"⚠️  Método 1 falhou (RPC não disponível): {str(e)}")

    # =========================================================================
    # MÉTODO 2: UPDATE via ORM com valor ISO-8601 com timezone
    # =========================================================================
    if not sucesso:
        print(f"\n{'─'*80}")
        print(f"[MÉTODO 2] ORM com ISO-8601 + Timezone")
        print(f"{'─'*80}")
        try:
            valor_iso = agora.isoformat()
            print(f"Valor ISO: {valor_iso}")

            response = supabase().table(TABELA_PRAZOS).update({
                "concluido": True,
                "concluido_em": valor_iso
            }).eq("id", id_prazo).execute()

            print(f"Update OK: {len(response.data)} registros")
            time.sleep(0.5)

            verificar = supabase().table(TABELA_PRAZOS).select(
                "id, concluido, concluido_em"
            ).eq("id", id_prazo).execute()

            if verificar.data:
                rec = verificar.data[0]
                data_salva = rec.get('concluido_em')
                print(f"[VERIFICAÇÃO] concluido_em = {data_salva}")
                if data_salva:
                    print(f"✅ [SUCESSO] Método 2 funcionou!")
                    sucesso = True
                else:
                    print(f"❌ [FALHOU] concluido_em continua vazio")

        except Exception as e:
            print(f"❌ Erro no Método 2: {str(e)}")

    # =========================================================================
    # MÉTODO 3: ORM com string simples YYYY-MM-DD HH:MM:SS
    # =========================================================================
    if not sucesso:
        print(f"\n{'─'*80}")
        print(f"[MÉTODO 3] ORM com String simples")
        print(f"{'─'*80}")
        try:
            valor_str = agora.strftime("%Y-%m-%d %H:%M:%S")
            print(f"Valor String: {valor_str}")

            response = supabase().table(TABELA_PRAZOS).update({
                "concluido": True,
                "concluido_em": valor_str
            }).eq("id", id_prazo).execute()

            print(f"Update OK: {len(response.data)} registros")
            time.sleep(0.5)

            verificar = supabase().table(TABELA_PRAZOS).select(
                "id, concluido, concluido_em"
            ).eq("id", id_prazo).execute()

            if verificar.data:
                rec = verificar.data[0]
                data_salva = rec.get('concluido_em')
                print(f"[VERIFICAÇÃO] concluido_em = {data_salva}")
                if data_salva:
                    print(f"✅ [SUCESSO] Método 3 funcionou!")
                    sucesso = True
                else:
                    print(f"❌ [FALHOU] concluido_em continua vazio")

        except Exception as e:
            print(f"❌ Erro no Método 3: {str(e)}")

    # =========================================================================
    # MÉTODO 4: Tentar com tipos NULL ou padrão
    # =========================================================================
    if not sucesso:
        print(f"\n{'─'*80}")
        print(f"[MÉTODO 4] Diagnóstico - Verificar coluna")
        print(f"{'─'*80}")
        try:
            # Tenta um update sem valor (deixa usar DEFAULT da coluna)
            print("Tentando update sem forçar valor...")

            response = supabase().table(TABELA_PRAZOS).update({
                "concluido": True
            }).eq("id", id_prazo).execute()

            print(f"Update OK: {len(response.data)} registros")
            time.sleep(0.5)

            verificar = supabase().table(TABELA_PRAZOS).select(
                "id, concluido, concluido_em"
            ).eq("id", id_prazo).execute()

            if verificar.data:
                rec = verificar.data[0]
                data_salva = rec.get('concluido_em')
                concluido_salvo = rec.get('concluido')
                print(f"[VERIFICAÇÃO]")
                print(f"  - concluido: {concluido_salvo} (type: {type(concluido_salvo).__name__})")
                print(f"  - concluido_em: {data_salva} (type: {type(data_salva).__name__})")

                if concluido_salvo:
                    if data_salva:
                        print(f"✅ Coluna tem DEFAULT que está funcionando!")
                        sucesso = True
                    else:
                        print(f"⚠️  DIAGNÓSTICO: concluido_em está sempre NULL")
                        print(f"    Possível causa: coluna pode ter CHECK constraint ou trigger")

        except Exception as e:
            print(f"❌ Erro no Método 4: {str(e)}")

    # =========================================================================
    # RESULTADO FINAL
    # =========================================================================
    print(f"\n{'='*80}")
    if sucesso:
        print(f"✅ [FINAL] Prazo {id_prazo} concluído com sucesso!")
        carregar_prazos.clear()
    else:
        print(f"❌ [FINAL] FALHOU em salvar a data com qualquer método!")
        print(f"\n🔍 DIAGNÓSTICO NECESSÁRIO:")
        print(f"   A coluna 'concluido_em' pode estar com uma restrição especial.")
        print(f"   Por favor, verifique no Supabase:")
        print(f"   - Tipo de dados da coluna")
        print(f"   - Constraints (NOT NULL, DEFAULT, CHECK)")
        print(f"   - Row Level Security (RLS) policies")
        print(f"   - Triggers ou stored procedures")

    print(f"{'='*80}\n")
    return sucesso

def concluir_prazo_agora_v2(id_prazo: int) -> bool:
    """
    ✨ VERSÃO CORRIGIDA: Usa EXATAMENTE o mesmo padrão que já funciona!

    A função que FUNCIONA (linha 2331) usa:
        data_iso = dt.datetime.combine(data_conclusao, dt.time(12, 0)).replace(tzinfo=TZ).isoformat()
        atualizar_campos({prazo['id']: {"concluido": True, "concluido_em": data_iso}})

    Esta é uma réplica simplificada com hora ATUAL em vez de hora 12:00.
    """
    import time

    print(f"\n{'='*80}")
    print(f"[CONCLUIR_AGORA_V2] Conclusão imediata (versão corrigida)")

    # 🎯 EXATAMENTE O PADRÃO QUE FUNCIONA (pesquisa de processos):
    # Usar data de hoje + hora fixa 12:00 (não hora atual!)
    # Isso evita problemas com timezone e formato

    data_conclusao = hoje()
    data_iso = dt.datetime.combine(data_conclusao, dt.time(12, 0)).replace(tzinfo=TZ).isoformat()

    print(f"[DATA] {data_conclusao}")
    print(f"[HORA] 12:00 (padrão comprovado)")
    print(f"[ISO] {data_iso}")

    try:
        print(f"[ENVIANDO] atualizar_campos() - padrão que FUNCIONA")

        # EXATAMENTE A MESMA CHAMADA que funciona:
        atualizar_campos({
            id_prazo: {
                "concluido": True,
                "concluido_em": data_iso
            }
        })

        time.sleep(0.5)

        # Verificar se foi salvo
        print(f"[VERIFICANDO] se foi realmente salvo...")
        verificar = supabase().table(TABELA_PRAZOS).select(
            "id, concluido, concluido_em"
        ).eq("id", id_prazo).execute()

        if verificar.data:
            rec = verificar.data[0]
            data_salva = rec.get('concluido_em')
            concluido_salvo = rec.get('concluido')

            print(f"[RESULTADO]")
            print(f"  concluido: {concluido_salvo}")
            print(f"  concluido_em: {data_salva}")

            if concluido_salvo and data_salva:
                print(f"✅ [SUCESSO] Ambos foram salvos!")
                print(f"{'='*80}\n")
                return True
            else:
                print(f"❌ [FALHOU] concluido_em ficou vazio")
                print(f"{'='*80}\n")
                return False
        else:
            print(f"❌ Prazo não encontrado")
            print(f"{'='*80}\n")
            return False

    except Exception as e:
        print(f"❌ [ERRO] {str(e)}")
        import traceback
        traceback.print_exc()
        print(f"{'='*80}\n")
        return False


def diagnosticar_coluna_supabase() -> dict:
    """
    Executa diagnóstico completo da coluna 'concluido_em' no Supabase.
    Retorna um dicionário com informações sobre o tipo, constraints, etc.
    """
    import time

    print(f"\n{'='*80}")
    print(f"[DIAGNÓSTICO] Iniciando análise da coluna 'concluido_em'")
    print(f"{'='*80}\n")

    diagnostico = {
        "coluna_existe": False,
        "tipo_dados": None,
        "nullable": None,
        "default": None,
        "erros": []
    }

    try:
        # Tentar obter informações da coluna via SQL
        print("[PASSO 1] Tentando obter metadados da coluna...")

        # Consulta para obter info da coluna
        sql = """
        SELECT column_name, data_type, is_nullable, column_default
        FROM information_schema.columns
        WHERE table_name = 'prazos' AND column_name = 'concluido_em'
        """

        # Tentar via RPC se disponível
        try:
            result = supabase().postgrest.rpc(
                'exec_sql',
                {'query': sql}
            ).execute()
            print(f"[RPC] Resultado: {result}")
            if result.data:
                diagnostico["coluna_existe"] = True
                info = result.data[0] if isinstance(result.data, list) else result.data
                diagnostico["tipo_dados"] = info.get('data_type', 'DESCONHECIDO')
                diagnostico["nullable"] = info.get('is_nullable', 'DESCONHECIDO')
                diagnostico["default"] = info.get('column_default', 'SEM DEFAULT')

        except:
            print("[RPC] RPC não disponível, tentando via SELECT direto...")
            diagnostico["erros"].append("RPC exec_sql não disponível")

        # Passo 2: Tentar atualizar um registro de teste
        print("\n[PASSO 2] Teste prático: tentando atualizar um prazo...")

        # Obter primeiro prazo
        prazos = supabase().table(TABELA_PRAZOS).select("id").limit(1).execute()
        if prazos.data:
            id_teste = prazos.data[0]['id']
            print(f"Usando prazo ID={id_teste} para teste")

            # Tentar update com valor simples
            valor_teste = "2026-10-09 16:00:00"
            try:
                resp = supabase().table(TABELA_PRAZOS).update({
                    "concluido_em": valor_teste
                }).eq("id", id_teste).execute()

                time.sleep(0.3)

                # Verificar o que foi salvo
                verificacao = supabase().table(TABELA_PRAZOS).select(
                    "concluido_em"
                ).eq("id", id_teste).execute()

                if verificacao.data:
                    valor_salvo = verificacao.data[0].get('concluido_em')
                    print(f"Tentei salvar: {valor_teste}")
                    print(f"Valor recuperado: {valor_salvo}")

                    if valor_salvo:
                        print(f"✅ Valor foi salvo! Tipo: {type(valor_salvo).__name__}")
                        diagnostico["teste_escrita"] = "SUCESSO"
                    else:
                        print(f"❌ Valor NOT foi salvo (ficou NULL/vazio)")
                        diagnostico["teste_escrita"] = "FALHOU - coluna recusa valores"
                        diagnostico["erros"].append("Coluna rejeita valores mesmo quando não NULL")

            except Exception as e:
                print(f"❌ Erro ao atualizar: {str(e)}")
                diagnostico["teste_escrita"] = f"ERRO: {str(e)}"
                diagnostico["erros"].append(str(e))

    except Exception as e:
        print(f"❌ Erro geral no diagnóstico: {str(e)}")
        diagnostico["erros"].append(str(e))

    print(f"\n{'='*80}")
    print(f"RESULTADO DO DIAGNÓSTICO:")
    print(f"{'='*80}")
    print(f"Coluna existe: {diagnostico.get('coluna_existe')}")
    print(f"Tipo de dados: {diagnostico.get('tipo_dados')}")
    print(f"Nullable: {diagnostico.get('nullable')}")
    print(f"Default: {diagnostico.get('default')}")
    print(f"Teste de escrita: {diagnostico.get('teste_escrita', 'NÃO EXECUTADO')}")
    if diagnostico.get('erros'):
        print(f"Erros encontrados: {diagnostico['erros']}")
    print(f"{'='*80}\n")

    return diagnostico

def inserir_audiencia(registro: dict) -> None:
    supabase().table(TABELA_AUDIENCIAS).insert(registro).execute()
    carregar_audiencias.clear()

def atualizar_audiencia(id_audiencia: int, campos: dict) -> None:
    """
    Atualiza uma audiência específica no Supabase com tratamento de erro robusto.

    Args:
        id_audiencia: ID da audiência a atualizar
        campos: Dicionário com os campos a atualizar
    """
    if not campos:
        return

    try:
        campos_validos = set(COLUNAS_AUDIENCIAS) - {"id", "created_at"}
        campos_filtrados = {k: v for k, v in campos.items() if k in campos_validos}

        if not campos_filtrados:
            st.warning("⚠️ Nenhum campo válido para atualizar!")
            return

        print(f"[DEBUG] Atualizando audiência ID={id_audiencia} com campos: {campos_filtrados}")

        response = supabase().table(TABELA_AUDIENCIAS).update(campos_filtrados).eq("id", id_audiencia).execute()

        print(f"[DEBUG] Response: {response}")

    except Exception as e:
        print(f"[ERRO] Erro ao atualizar audiência: {e}")
        import traceback
        traceback.print_exc()
        st.error(f"❌ Erro ao atualizar audiência: {str(e)}")
        raise
    finally:
        carregar_audiencias.clear()

def excluir_audiencia(id_audiencia: int) -> None:
    supabase().table(TABELA_AUDIENCIAS).delete().eq("id", id_audiencia).execute()
    carregar_audiencias.clear()

def inserir_pericia(registro: dict) -> None:
    supabase().table(TABELA_PERICIAS).insert(registro).execute()
    carregar_pericias.clear()

def atualizar_pericia(id_pericia: int, campos: dict) -> None:
    supabase().table(TABELA_PERICIAS).update(campos).eq("id", id_pericia).execute()
    carregar_pericias.clear()

def excluir_pericia(id_pericia: int) -> None:
    supabase().table(TABELA_PERICIAS).delete().eq("id", id_pericia).execute()
    carregar_pericias.clear()

def enriquecer(df: pd.DataFrame) -> pd.DataFrame:
    ref = np.datetime64(hoje())
    fatal = df["data_fatal"].values.astype("datetime64[D]")
    df["dias_corridos"] = (fatal - ref).astype(int)
    df["dias_uteis"] = np.busday_count(ref, fatal, holidays=FERIADOS)
    d = df["dias_corridos"]
    df["faixa"] = np.select(
        [df["concluido"], d < 0, d == 0, d <= 3, d <= 7],
        ["Concluído", "Vencido", "Hoje", "Até 3 dias", "Até 7 dias"],
        default="Futuro",
    )
    df["situacao"] = df["faixa"].map(FAIXAS)
    return df

def gerar_csv_pauta(df_prazos: pd.DataFrame, df_processos: pd.DataFrame = None):
    if df_prazos.empty:
        return pd.DataFrame()

    df_export = df_prazos[["cliente", "processo", "titulo", "data_fatal"]].copy()
    df_export["cliente_primeiro"] = df_export["cliente"].apply(lambda x: x.split()[0] if pd.notna(x) else "")

    if df_processos is not None:
        processos_desc = df_processos[["numero", "descricao"]].copy()
        df_export = df_export.merge(processos_desc, left_on="processo", right_on="numero", how="left")
        df_export["descricao"] = df_export["descricao"].fillna("-")
    else:
        df_export["descricao"] = "-"

    df_export = df_export[["cliente_primeiro", "processo", "titulo", "data_fatal", "descricao"]]

    try:
        df_export["data_fatal"] = pd.to_datetime(df_export["data_fatal"]).dt.strftime("%d/%m/%Y")
    except:
        df_export["data_fatal"] = df_export["data_fatal"].astype(str)

    df_export = df_export.rename(columns={
        "cliente_primeiro": "Cliente",
        "processo": "Nº Processo",
        "titulo": "Título",
        "data_fatal": "Data Fatal",
        "descricao": "Descrição"
    })

    return df_export

def resumo_o_que_fazer(texto, limite: int = 200) -> str:
    """
    Resume as observações do prazo para a pauta impressa:
    - tira as linhas automáticas da leitura de despacho (⏱️ Prazo / 📄 Despacho);
    - mantém o que o usuário escreveu;
    - se só houver o trecho do despacho, usa uma versão curta dele.
    """
    if texto is None or (isinstance(texto, float) and pd.isna(texto)):
        return "-"
    texto = str(texto).strip()
    if not texto:
        return "-"

    linhas_usuario, trecho_despacho = [], ""
    for linha in texto.splitlines():
        l = linha.strip()
        if not l:
            continue
        if l.startswith("⏱️ Prazo:") or l.startswith("⏱ Prazo:"):
            continue
        if l.startswith("📄 Despacho:"):
            trecho_despacho = l.replace("📄 Despacho:", "").strip()
            continue
        linhas_usuario.append(l)

    resumo = " / ".join(linhas_usuario) if linhas_usuario else trecho_despacho
    resumo = re.sub(r"\s+", " ", resumo).strip()
    if not resumo:
        return "-"
    if len(resumo) > limite:
        resumo = resumo[:limite].rsplit(" ", 1)[0].rstrip(",;:.") + "…"
    return resumo

def gerar_excel_bonito(df_prazos: pd.DataFrame, df_processos: pd.DataFrame = None):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    import tempfile

    if df_prazos.empty:
        return None

    df_export = df_prazos[["cliente", "processo", "titulo", "data_fatal", "descricao"]].copy()
    df_export = df_export.rename(columns={"descricao": "o_que_fazer"})
    df_export["cliente"] = df_export["cliente"].apply(lambda x: x.split()[0] if pd.notna(x) and x else "")
    df_export["o_que_fazer"] = df_export["o_que_fazer"].apply(resumo_o_que_fazer)

    # Tipo de ação: vem do cadastro do processo
    if df_processos is not None and not df_processos.empty:
        processos_desc = (
            df_processos[["numero", "descricao"]]
            .drop_duplicates(subset=["numero"], keep="first")
            .rename(columns={"descricao": "acao"})
        )
        df_export = df_export.merge(processos_desc, left_on="processo", right_on="numero", how="left")
        df_export["acao"] = df_export["acao"].fillna("-").replace("", "-")
    else:
        df_export["acao"] = "-"

    try:
        df_export["data_fatal"] = pd.to_datetime(df_export["data_fatal"]).dt.strftime("%d/%m/%Y")
    except:
        df_export["data_fatal"] = df_export["data_fatal"].astype(str)

    colunas = [
        ("cliente", "Cliente", 15, "left"),
        ("processo", "Nº Processo", 28, "left"),
        ("titulo", "Prazo", 24, "left"),
        ("data_fatal", "Data Fatal", 13, "center"),
        ("acao", "Ação", 26, "left"),
        ("o_que_fazer", "O que fazer", 55, "left"),
    ]

    wb = Workbook()
    ws = wb.active
    ws.title = "Pauta"

    header_fill = PatternFill(start_color="1f4788", end_color="1f4788", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=12)
    border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    alinhamentos = {
        "center": Alignment(horizontal="center", vertical="center", wrap_text=True),
        "left": Alignment(horizontal="left", vertical="center", wrap_text=True),
    }

    for col_num, (_, titulo, largura, _) in enumerate(colunas, 1):
        cell = ws.cell(row=1, column=col_num)
        cell.value = titulo
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = alinhamentos["center"]
        cell.border = border
        ws.column_dimensions[cell.column_letter].width = largura

    for row_num, (_, row) in enumerate(df_export.iterrows(), 2):
        for col_num, (campo, _, _, alinhamento) in enumerate(colunas, 1):
            cell = ws.cell(row=row_num, column=col_num)
            cell.value = row[campo]
            cell.alignment = alinhamentos[alinhamento]
            cell.border = border

    # Impressão: paisagem, cabeçalho repetido em cada página e ajuste à largura da folha
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:1"
    ws.freeze_panes = "A2"

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        wb.save(tmp.name)
        return tmp.name

def gerar_audiencias_excel(df_audiencias: pd.DataFrame):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    import tempfile

    if df_audiencias.empty:
        return None

    df_export = df_audiencias[["processo", "autor", "reu", "sala", "data_audiencia", "hora_inicio", "hora_termino", "formato", "tipo", "status"]].copy()

    try:
        df_export["data_audiencia"] = pd.to_datetime(df_export["data_audiencia"]).dt.strftime("%d/%m/%Y")
    except:
        df_export["data_audiencia"] = df_export["data_audiencia"].astype(str)

    df_export["hora_inicio"] = df_export["hora_inicio"].astype(str)
    df_export["hora_termino"] = df_export["hora_termino"].astype(str)

    wb = Workbook()
    ws = wb.active
    ws.title = "Audiências"

    header_fill = PatternFill(start_color="1f4788", end_color="1f4788", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=12)
    border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_align = Alignment(horizontal="left", vertical="center", wrap_text=True)

    headers = ["Nº Processo", "Autor", "Réu", "Sala", "Data", "Início", "Término", "Formato", "Tipo", "Status"]
    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_num)
        cell.value = header
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center_align
        cell.border = border

    for row_num, (idx, row) in enumerate(df_export.iterrows(), 2):
        ws.cell(row=row_num, column=1).value = row["processo"]
        ws.cell(row=row_num, column=1).alignment = left_align
        ws.cell(row=row_num, column=1).border = border

        ws.cell(row=row_num, column=2).value = row["autor"]
        ws.cell(row=row_num, column=2).alignment = left_align
        ws.cell(row=row_num, column=2).border = border

        ws.cell(row=row_num, column=3).value = row["reu"]
        ws.cell(row=row_num, column=3).alignment = left_align
        ws.cell(row=row_num, column=3).border = border

        ws.cell(row=row_num, column=4).value = row["sala"]
        ws.cell(row=row_num, column=4).alignment = center_align
        ws.cell(row=row_num, column=4).border = border

        ws.cell(row=row_num, column=5).value = row["data_audiencia"]
        ws.cell(row=row_num, column=5).alignment = center_align
        ws.cell(row=row_num, column=5).border = border

        ws.cell(row=row_num, column=6).value = row["hora_inicio"]
        ws.cell(row=row_num, column=6).alignment = center_align
        ws.cell(row=row_num, column=6).border = border

        ws.cell(row=row_num, column=7).value = row["hora_termino"]
        ws.cell(row=row_num, column=7).alignment = center_align
        ws.cell(row=row_num, column=7).border = border

        ws.cell(row=row_num, column=8).value = row["formato"]
        ws.cell(row=row_num, column=8).alignment = center_align
        ws.cell(row=row_num, column=8).border = border

        ws.cell(row=row_num, column=9).value = row["tipo"]
        ws.cell(row=row_num, column=9).alignment = center_align
        ws.cell(row=row_num, column=9).border = border

        ws.cell(row=row_num, column=10).value = row["status"]
        ws.cell(row=row_num, column=10).alignment = center_align
        ws.cell(row=row_num, column=10).border = border

    ws.column_dimensions['A'].width = 20
    ws.column_dimensions['B'].width = 20
    ws.column_dimensions['C'].width = 20
    ws.column_dimensions['D'].width = 15
    ws.column_dimensions['E'].width = 15
    ws.column_dimensions['F'].width = 12
    ws.column_dimensions['G'].width = 12
    ws.column_dimensions['H'].width = 15
    ws.column_dimensions['I'].width = 15
    ws.column_dimensions['J'].width = 15

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        wb.save(tmp.name)
        return tmp.name

def tabela_status(df: pd.DataFrame, processos_df: pd.DataFrame = None, prefix: str = "main", filtro_responsavel: str = None) -> None:
    """
    PASSO 2: Coluna "Dias Úteis" ✅
    PASSO 3: Filtro por responsável ✅
    """
    if df.empty:
        st.info("Nenhum registro.")
        return

    df_vis = df.copy()

    modal_key_aberta = f"prazo_modal_{prefix}_aberta"
    modal_key_id = f"prazo_modal_{prefix}_id"
    modal_key_modo = f"prazo_modal_{prefix}_modo"

    st.session_state.setdefault(modal_key_aberta, False)
    st.session_state.setdefault(modal_key_id, None)
    st.session_state.setdefault(modal_key_modo, None)

    # ===== PASSO 3: FILTRO POR RESPONSÁVEL =====
    if filtro_responsavel and filtro_responsavel != "Todos":
        df_vis = df_vis[df_vis["responsavel"] == filtro_responsavel]

    if df_vis.empty:
        st.info(f"Nenhum registro para {filtro_responsavel if filtro_responsavel else 'este filtro'}.")
        return

    df_vis["cliente_primeiro"] = df_vis["cliente"].apply(lambda x: x.split()[0] if x else "")

    if processos_df is not None:
        processos_parte = processos_df[["numero", "parte_contraria"]].drop_duplicates(subset=["numero"], keep="first").copy()
        df_vis = df_vis.merge(processos_parte, left_on="processo", right_on="numero", how="left")
        df_vis["parte_primeiro"] = df_vis["parte_contraria"].apply(lambda x: x.split()[0] if pd.notna(x) and x else "")
        df_vis["cliente_parte"] = df_vis.apply(
            lambda row: f"{row['cliente_primeiro']} / {row['parte_primeiro']}" if row['parte_primeiro'] else row['cliente_primeiro'],
            axis=1
        )
    else:
        df_vis["cliente_parte"] = df_vis["cliente_primeiro"]

    df_vis["data_interna_fmt"] = df_vis["data_interna"].apply(lambda x: x.strftime("%d/%m/%Y") if pd.notna(x) else "")
    df_vis["data_fatal_fmt"] = df_vis["data_fatal"].apply(lambda x: x.strftime("%d/%m/%Y") if pd.notna(x) else "")

    # ===== PASSO 2: COLUNA DIAS ÚTEIS =====
    colunas_vis = [
        "id", "situacao", "titulo", "processo", "cliente_parte",
        "data_interna_fmt", "data_fatal_fmt", "dias_uteis",
        "responsavel", "prioridade",
    ]

    vis = (
        df_vis.assign(_p=df_vis["prioridade"].map(ORDEM_PRIORIDADE))
        .sort_values(["dias_uteis"])[colunas_vis]
        .drop_duplicates(subset=["processo", "titulo", "data_fatal_fmt"], keep="first")
        .set_index("id")
        .rename(columns={
            "id": "ID",
            "situacao": "Situação",
            "titulo": "Título",
            "processo": "Nº Processo",
            "cliente_parte": "Cliente / Parte Contrária",
            "data_interna_fmt": "Prazo Interno",
            "data_fatal_fmt": "Data Fatal",
            "dias_uteis": "Dias Úteis",
            "responsavel": "Responsável",
            "prioridade": "Prioridade"
        })
    )

    # ===== EXIBIR TABELA COM BOTÕES 🔍 =====
    col_sit, col_titulo, col_proc, col_cliente, col_data_int, col_data_fat, col_dias, col_resp, col_acao = st.columns([1, 1.8, 1.3, 1.5, 1.3, 1.3, 1, 1.3, 0.6])

    with col_sit:
        st.markdown("**Sit.**")
    with col_titulo:
        st.markdown("**Título**")
    with col_proc:
        st.markdown("**Processo**")
    with col_cliente:
        st.markdown("**Cliente**")
    with col_data_int:
        st.markdown("**P. Interno**")
    with col_data_fat:
        st.markdown("**Data Fatal**")
    with col_dias:
        st.markdown("**Dias**")
    with col_resp:
        st.markdown("**Responsável**")
    with col_acao:
        st.markdown("**Ação**")

    st.divider()

    # Exibir cada linha
    for idx, (_, row) in enumerate(df_vis.iterrows()):
        col_sit, col_titulo, col_proc, col_cliente, col_data_int, col_data_fat, col_dias, col_resp, col_acao = st.columns([1, 1.8, 1.3, 1.5, 1.3, 1.3, 1, 1.3, 0.6])

        with col_sit:
            situacao_icon = "✅" if df[df["id"] == row["id"]].iloc[0].get("concluido", False) else "⏳"
            st.caption(f"{situacao_icon}")
        with col_titulo:
            st.caption(row["titulo"][:20])
        with col_proc:
            st.caption(str(row["processo"])[:12] if row["processo"] else "—")
        with col_cliente:
            st.caption(row["cliente_parte"][:15])
        with col_data_int:
            st.caption(row["data_interna_fmt"])
        with col_data_fat:
            st.caption(row["data_fatal_fmt"])
        with col_dias:
            st.caption(str(row["dias_uteis"]))
        with col_resp:
            st.caption(row["responsavel"][:12])
        with col_acao:
            if st.button("🔍", key=f"btn_status_prazo_{row['id']}_{prefix}", help="Ver detalhes", use_container_width=True):
                st.session_state.abrir_prazo_id = int(row["id"])
                st.rerun()

    st.divider()
    st.subheader("⚙️ Gerenciar Prazo")

    df_ativos = df[~df["arquivado"]].copy()

    # ===== MERGE COM PARTE CONTRÁRIA PARA A SEÇÃO GERENCIAR =====
    if processos_df is not None and not processos_df.empty:
        processos_gerenciar = processos_df[["numero", "parte_contraria"]].drop_duplicates(subset=["numero"], keep="first").copy()
        df_ativos = df_ativos.merge(processos_gerenciar, left_on="processo", right_on="numero", how="left")

    if df_ativos.empty:
        st.info("Nenhum prazo ativo.")
        return

    # ===== PASSO 3: FILTRO POR RESPONSÁVEL NA SEÇÃO GERENCIAR =====
    filtro_gerenciar_key = f"filtro_gerenciar_{prefix}"
    st.session_state.setdefault(filtro_gerenciar_key, "Todos")

    st.write("**Filtrar por responsável:**")
    filtro_resp_gerenciar = st.selectbox(
        "Selecione um responsável",
        ["Todos"] + RESPONSAVEIS,
        key=f"select_filtro_gerenciar_{prefix}",
        label_visibility="collapsed"
    )
    st.session_state[filtro_gerenciar_key] = filtro_resp_gerenciar

    df_ativos_filtrado = df_ativos.copy()
    if filtro_resp_gerenciar and filtro_resp_gerenciar != "Todos":
        df_ativos_filtrado = df_ativos_filtrado[df_ativos_filtrado["responsavel"] == filtro_resp_gerenciar]

    col1, col2 = st.columns([2, 1])

    opcoes_display = ["📌 Selecione um prazo..."]
    opcoes_ids = [None]

    for _, row in df_ativos_filtrado.iterrows():
        # Montar a exibição com cliente, parte contrária (se houver) e título
        cliente_display = row['cliente']
        if pd.notna(row.get('parte_contraria', '')) and row.get('parte_contraria', ''):
            cliente_display = f"{cliente_display} / {row['parte_contraria']}"

        opcoes_display.append(f"{cliente_display} | {row['titulo']} | {row['data_fatal'].strftime('%d/%m/%Y')}")
        opcoes_ids.append(row['id'])

    if len(opcoes_display) == 1:
        st.info(f"Nenhum prazo para {filtro_resp_gerenciar if filtro_resp_gerenciar != 'Todos' else 'exibir'}.")
        return

    id_sel_idx = col1.selectbox(
        "Clique no prazo para ver detalhes:",
        options=range(len(opcoes_display)),
        format_func=lambda x: opcoes_display[x],
        key=f"sel_prazo_idx_{prefix}"
    )

    if col2.button("📂 Ver Detalhes", use_container_width=True, type="primary", key=f"btn_det_prazo_{prefix}"):
        if st.session_state.get(f"sel_prazo_idx_{prefix}", 0) > 0:
            id_sel = opcoes_ids[st.session_state.get(f"sel_prazo_idx_{prefix}", 0)]
            st.session_state[modal_key_id] = id_sel
            st.session_state[modal_key_modo] = "detalhes"
            st.session_state[modal_key_aberta] = True
            st.rerun()
        else:
            st.warning("⚠️ Selecione um prazo primeiro!")

    if st.session_state.get(modal_key_aberta) and st.session_state.get(modal_key_id):
        id_prazo = st.session_state[modal_key_id]
        prazo = df[df["id"] == id_prazo].iloc[0]

        st.divider()
        st.subheader(f"⚙️ {prazo['titulo']}")

        if st.session_state.get(modal_key_modo) == "detalhes":
            st.info("📋 Detalhes Completos do Prazo")

            parte_contraria = ""
            descricao_processo = ""
            if processos_df is not None and prazo['processo']:
                proc_match = processos_df[processos_df['numero'] == prazo['processo']]
                if not proc_match.empty:
                    parte_contraria = proc_match.iloc[0]['parte_contraria']
                    descricao_processo = proc_match.iloc[0]['descricao']

            col1, col2 = st.columns(2)
            col1.write(f"**Cliente:** {prazo['cliente']}")
            col2.write(f"**Nº Processo:** {prazo['processo']}")

            if parte_contraria:
                st.write(f"**Parte Contrária:** {parte_contraria}")

            if descricao_processo:
                st.write(f"**Ação:** {descricao_processo}")

            col1, col2 = st.columns(2)
            col1.write(f"**Responsável:** {prazo['responsavel']}")
            col2.write(f"**Prioridade:** {prazo['prioridade']}")

            col1, col2 = st.columns(2)
            col1.write(f"**Prazo Interno:** {prazo['data_interna'].strftime('%d/%m/%Y') if pd.notna(prazo['data_interna']) else 'Não definido'}")
            col2.write(f"**Data Fatal:** {prazo['data_fatal'].strftime('%d/%m/%Y')}")

            st.write(f"**Tipo:** {prazo['tipo']}")

            if prazo['descricao']:
                st.divider()
                st.subheader("📌 Observações Anteriores")
                st.info(prazo['descricao'])

            st.divider()
            st.subheader("📝 O QUE DEVE SER FEITO")

            with st.form(f"form_dicas_{id_prazo}"):
                dicas = st.text_area(
                    "Anote aqui as dicas, passos e informações para cumprir este prazo:",
                    value=prazo['descricao'] or "",
                    height=150,
                    placeholder="Ex: \n- Buscar artigos CPC 150-200\n- Citar jurisprudência STJ\n- Anexar RG, CPF e comprovante de residência\n- Enviar ao tribunal até 15h",
                    key=f"dicas_{id_prazo}"
                )

                if st.form_submit_button("💾 Salvar Dicas", use_container_width=True, type="primary"):
                    atualizar_campos({id_prazo: {"descricao": dicas}})
                    st.session_state.aviso = "✅ Dicas salvas!"
                    st.session_state.editor_v += 1
                    st.rerun()

            st.divider()
            st.subheader("⚙️ Ações")

            col1, col2, col3, col4 = st.columns(4)

            with col1:
                if st.button("✏️ Editar Prazo", use_container_width=True, type="secondary", key=f"btn_edit_{prefix}_{id_prazo}"):
                    st.session_state[modal_key_modo] = "editar"
                    st.rerun()

            with col2:
                if st.button("✅ Concluído", use_container_width=True, type="primary", key=f"btn_concluido_{prefix}_{id_prazo}"):
                    st.session_state[modal_key_modo] = "concluir_com_obs"
                    st.rerun()

            with col3:
                if st.button("📦 Arquivar", use_container_width=True, type="secondary", key=f"btn_arquivar_{prefix}_{id_prazo}"):
                    st.session_state[modal_key_modo] = "confirmar_arquivar"
                    st.rerun()

            with col4:
                if st.button("❌ Excluir", use_container_width=True, type="secondary", key=f"btn_excluir_{prefix}_{id_prazo}"):
                    st.session_state[modal_key_modo] = "confirmar_excluir"
                    st.rerun()

            st.divider()
            col_fechar = st.columns([3, 1])
            with col_fechar[1]:
                if st.button("🔙 Fechar", use_container_width=True, type="secondary", key=f"btn_fechar_{prefix}_{id_prazo}"):
                    st.session_state[modal_key_aberta] = False
                    st.session_state[modal_key_modo] = None
                    st.rerun()

        elif st.session_state.get(modal_key_modo) == "editar":
            with st.form(f"form_{prefix}_{id_prazo}"):
                novo_titulo = st.text_input("Título", value=prazo["titulo"], key=f"edit_titulo_{prefix}_{id_prazo}")

                col1, col2 = st.columns(2)
                with col1:
                    novo_responsavel = st.selectbox("Responsável", RESPONSAVEIS, index=RESPONSAVEIS.index(prazo["responsavel"]) if prazo["responsavel"] in RESPONSAVEIS else 0, key=f"edit_resp_{prefix}_{id_prazo}")
                with col2:
                    nova_prioridade = st.selectbox("Prioridade", PRIORIDADES, index=PRIORIDADES.index(prazo["prioridade"]), key=f"edit_prio_{prefix}_{id_prazo}")

                col1, col2 = st.columns(2)
                nova_interna = col1.date_input("Prazo Interno", value=prazo["data_interna"], format="DD/MM/YYYY", key=f"edit_interna_{prefix}_{id_prazo}")
                nova_fatal = col2.date_input("Data Fatal", value=prazo["data_fatal"], format="DD/MM/YYYY", key=f"edit_fatal_{prefix}_{id_prazo}")

                # Se o prazo está concluído, permitir editar a data de conclusão
                if prazo.get("concluido"):
                    st.divider()
                    st.info("📅 **Data de Conclusão**")

                    if pd.notna(prazo.get("concluido_em")):
                        data_conc_atual = pd.Timestamp(prazo["concluido_em"]).date()
                    else:
                        data_conc_atual = hoje()

                    nova_conclusao = st.date_input(
                        "Alterar data de conclusão",
                        value=data_conc_atual,
                        format="DD/MM/YYYY",
                        key=f"edit_conclusao_{prefix}_{id_prazo}"
                    )
                else:
                    nova_conclusao = None

                nova_descricao = st.text_area("Observações", value=prazo["descricao"] or "", key=f"edit_desc_{prefix}_{id_prazo}")

                if nova_fatal:
                    dias = (np.datetime64(nova_fatal) - np.datetime64(hoje())).astype(int)
                    if dias < 0:
                        sit = "🔴 Vencido"
                    elif dias == 0:
                        sit = "🟠 Hoje"
                    elif dias <= 3:
                        sit = "🟡 Até 3d"
                    elif dias <= 7:
                        sit = "🔵 Até 7d"
                    else:
                        sit = "🟢 Futuro"
                    st.info(f"📌 Nova Situação: {sit}")

                c1, c2 = st.columns(2)
                with c1:
                    if st.form_submit_button("💾 Salvar", type="primary", use_container_width=True):
                        campos_atualizar = {
                            "titulo": novo_titulo,
                            "responsavel": novo_responsavel,
                            "prioridade": nova_prioridade,
                            "data_fatal": nova_fatal.isoformat(),
                            "data_interna": nova_interna.isoformat() if nova_interna else None,
                            "descricao": nova_descricao or None
                        }

                        # Se o prazo é concluído e a data foi alterada
                        if prazo.get("concluido") and nova_conclusao:
                            # Converter a data para timestamp ISO
                            data_conc_iso = dt.datetime.combine(nova_conclusao, dt.time(12, 0)).replace(tzinfo=TZ).isoformat()
                            campos_atualizar["concluido_em"] = data_conc_iso

                        atualizar_campos({id_prazo: campos_atualizar})
                        st.session_state.aviso = "✅ Prazo atualizado!"
                        st.session_state[modal_key_aberta] = False
                        st.session_state.editor_v += 1
                        st.rerun()
                with c2:
                    if st.form_submit_button("❌ Cancelar", use_container_width=True):
                        st.session_state[modal_key_modo] = "detalhes"
                        st.rerun()

        elif st.session_state.get(modal_key_modo) == "confirmar_arquivar":
            st.warning("⚠️ Tem certeza que deseja arquivar?")
            st.write(f"**Cliente:** {prazo['cliente']}")
            st.write(f"**Título (Prazo):** {prazo['titulo']}")
            c1, c2 = st.columns(2)
            with c1:
                if st.button("✅ SIM, Arquivar", use_container_width=True, type="primary", key=f"btn_sim_arq_{prefix}_{id_prazo}"):
                    arquivar_prazo(id_prazo)
                    carregar_prazos.clear()
                    carregar_processos.clear()
                    st.session_state.aviso = "✅ Arquivado!"
                    st.session_state[modal_key_aberta] = False
                    st.session_state.editor_v += 1
                    st.rerun()
            with c2:
                if st.button("❌ NÃO, Cancelar", use_container_width=True, key=f"btn_nao_arq_{prefix}_{id_prazo}"):
                    st.session_state[modal_key_modo] = "detalhes"
                    st.rerun()

        elif st.session_state.get(modal_key_modo) == "concluir_com_obs":
            st.warning("📝 Adicione anotações sobre este prazo antes de concluir")
            st.write(f"**Cliente:** {prazo['cliente']}")
            st.write(f"**Título (Prazo):** {prazo['titulo']}")

            with st.form(f"form_concluir_{prefix}_{id_prazo}"):
                anotacoes = st.text_area(
                    "O que foi feito neste prazo?",
                    placeholder="Ex: Petição inicial enviada com documentos anexados...",
                    height=120,
                    key=f"anol_{prefix}_{id_prazo}"
                )

                c1, c2 = st.columns(2)
                with c1:
                    if st.form_submit_button("✅ Concluir com Anotações", type="primary", use_container_width=True):
                        obs_antiga = prazo['descricao'] or ""
                        if obs_antiga:
                            obs_nova = f"{obs_antiga}\n\n✅ CONCLUÍDO: {anotacoes}"
                        else:
                            obs_nova = f"✅ CONCLUÍDO: {anotacoes}"

                        data_conclusao = dt.datetime.now(TZ)
                        data_iso = data_conclusao.isoformat()
                        data_apenas = data_conclusao.strftime('%d/%m/%Y')

                        st.write(f"🔧 Salvando: ID={id_prazo}, data={data_iso}")
                        print(f"[DEBUG] ID={id_prazo}, concluido_em={data_iso}")

                        # Salvar diretamente no Supabase
                        try:
                            resp = supabase().table(TABELA_PRAZOS).update({
                                "concluido": True,
                                "concluido_em": data_iso,
                                "descricao": obs_nova
                            }).eq("id", id_prazo).execute()
                            st.write(f"✅ Salvo! Resposta: {resp.data}")
                            print(f"[OK] Resposta: {resp.data}")
                        except Exception as e:
                            st.error(f"❌ Erro: {str(e)}")
                            print(f"[ERRO] {str(e)}")

                        carregar_prazos.clear()
                        st.success(f"✅ Concluído em {data_apenas}!")
                        st.session_state[modal_key_aberta] = False
                        st.session_state.editor_v += 1
                        st.rerun()

                with c2:
                    if st.form_submit_button("❌ Cancelar", use_container_width=True):
                        st.session_state[modal_key_modo] = "detalhes"
                        st.rerun()

        elif st.session_state.get(modal_key_modo) == "confirmar_excluir":
            st.error("🔴 ATENÇÃO: Excluir é permanente!")
            st.write(f"**Cliente:** {prazo['cliente']}")
            st.write(f"**Título (Prazo):** {prazo['titulo']}")
            st.caption("⚠️ Esta ação NÃO pode ser desfeita!")
            c1, c2 = st.columns(2)
            with c1:
                if st.button("🗑️ SIM, Excluir", use_container_width=True, type="primary", key=f"btn_sim_exc_{prefix}_{id_prazo}"):
                    excluir_prazo(id_prazo)
                    carregar_prazos.clear()
                    carregar_processos.clear()
                    st.session_state.aviso = "✅ Prazo excluído!"
                    st.session_state[modal_key_aberta] = False
                    st.session_state.editor_v += 1
                    st.rerun()
            with c2:
                if st.button("❌ NÃO, Cancelar", use_container_width=True, key=f"btn_nao_exc_{prefix}_{id_prazo}"):
                    st.session_state[modal_key_modo] = "detalhes"
                    st.rerun()

def sidebar_novo_prazo(
    processos_df: pd.DataFrame,
    processo_fixo: str | None = None,
    titulo_fixo: str | None = None,
    obs_inicial: str = "",
) -> None:
    """
    PASSO 6: Impedir duplicação de prazos ✅
    """
    v = st.session_state.form_v

    processos_ativos = processos_df[processos_df["ativo"]].sort_values("numero")

    processo = None
    cliente = ""
    parte_adversaria = ""

    if processo_fixo:
        # Processo já escolhido (ex.: lançado de dentro de Processos Cadastrados)
        processo = processo_fixo
    else:
        st.write("**Nº Processo** \\*")

        # Campo de texto com botão de LIMPAR
        col_busca, col_limpar = st.columns([9, 1])

        with col_busca:
            busca_proc = st.text_input(
                "Digite o número ou cliente",
                value="",
                key=f"busca_proc_{v}",
                label_visibility="collapsed",
                placeholder="Digite 3+ letras para buscar...",
                max_chars=100
            )

        with col_limpar:
            if st.button("🗑️", key=f"limpar_proc_{v}", help="Limpar pesquisa", use_container_width=True):
                st.session_state[f"busca_proc_{v}"] = ""
                st.rerun()

        # Se digitou 3+ caracteres, mostrar selectbox com opções
        if len(busca_proc) >= 3:
            busca_lower = busca_proc.lower().strip()

            # Filtrar processos por NÚMERO ou CLIENTE
            processos_filtrados = processos_ativos[
                (processos_ativos["numero"].str.contains(busca_lower, case=False, na=False, regex=False)) |
                (processos_ativos["cliente"].str.contains(busca_lower, case=False, na=False, regex=False))
            ]

            if not processos_filtrados.empty:
                st.caption(f"📋 {len(processos_filtrados)} processo(s) encontrado(s):")

                # Selectbox com as opções (mostrando número e cliente)
                processo = st.selectbox(
                    "Selecione:",
                    options=processos_filtrados["numero"].values,
                    format_func=lambda x: f"{x} — {processos_filtrados[processos_filtrados['numero']==x]['cliente'].values[0]}",
                    index=0,
                    label_visibility="collapsed",
                    key=f"sel_proc_{v}"
                )
            else:
                st.warning(f"❌ Nenhum processo encontrado com '{busca_proc}'")

    if processo:
        cliente = processos_ativos[processos_ativos["numero"] == processo]["cliente"].values[0]
        parte_adversaria = processos_ativos[processos_ativos["numero"] == processo]["parte_contraria"].values[0]

        col1, col2 = st.columns(2)
        with col1:
            st.markdown(f"**Cliente**")
            st.markdown(f"### **{cliente}**")
        with col2:
            st.markdown(f"**Parte Adversária**")
            st.markdown(f"### **{parte_adversaria}**")

        st.success(f"✅ Processo selecionado: **{processo}**")

    titulo = ""
    if titulo_fixo:
        # Título já escolhido (ex.: sugerido pela leitura do despacho)
        titulo = titulo_fixo
    else:
        st.write("**Título** \\*")
        busca_titulo = st.text_input(
            "Digite para filtrar atalhos jurídicos",
            value="",
            placeholder="Ex: RO, recurso, contestação, manifestação...",
            key=f"busca_{v}",
            label_visibility="collapsed"
        )

        if busca_titulo:
            # Busca pelo código (RO, CONT...) OU pelo nome (recurso, contestação...), sem ligar para acentos
            termo = remover_acentos(busca_titulo.strip())
            encontrados = [
                k for k in ATALHOS
                if termo in remover_acentos(k) or termo in remover_acentos(ATALHOS[k])
            ]
            # Ordem: código exato (ex.: RO) > código que começa igual > nome que começa igual > o resto
            encontrados.sort(key=lambda k: (
                remover_acentos(k) != termo and f"({termo})" not in remover_acentos(ATALHOS[k]),
                not remover_acentos(k).startswith(termo),
                not remover_acentos(ATALHOS[k]).startswith(termo),
            ))
            atalhos_filtrados = {k: ATALHOS[k] for k in encontrados}
            texto_livre = busca_titulo.strip()
            opcao_livre = f"✏️ Usar como digitado: {texto_livre}"
            opcoes_titulo = list(atalhos_filtrados.keys()) + [opcao_livre]
            if not atalhos_filtrados:
                st.caption("Nenhum atalho com esse nome. Você pode usar o texto como digitado.")
            titulo_atalho = st.selectbox(
                "Atalhos encontrados:",
                options=opcoes_titulo,
                format_func=lambda x: x if x == opcao_livre else f"{x} — {atalhos_filtrados[x]}",
                key=f"ta_{v}",
                label_visibility="collapsed"
            )
            titulo = texto_livre if titulo_atalho == opcao_livre else atalhos_filtrados[titulo_atalho]
        else:
            st.caption("👉 Digite acima para ver os atalhos disponíveis")

    if titulo:
        st.caption(f"📌 Selecionado: **{titulo}**")

    with st.form(f"cad_{v}"):
        # ✨ NOVO: Campo Fase obrigatório DENTRO do formulário
        fase = st.selectbox(
            "Fase do Processo *",
            options=FASES_PROCESSO,
            index=0,
            key=f"fase_{v}"
        )

        tipo = st.selectbox("Tipo *", TIPOS, index=0, key=f"t_{v}")

        responsavel = st.radio("Responsável *", RESPONSAVEIS, horizontal=True, key=f"r_{v}")
        c1, c2 = st.columns(2)
        data_interna = c1.date_input("Prazo Interno", value=None, format="DD/MM/YYYY", key=f"i_{v}")
        data_fatal = c2.date_input("Data Fatal *", value=None, format="DD/MM/YYYY", key=f"f_{v}")

        prioridade = st.select_slider("Prioridade", PRIORIDADES, value="Normal", key=f"pr_{v}")
        chave_obs = f"d_{v}_{abs(hash(obs_inicial)) % 10**8}" if obs_inicial else f"d_{v}"
        observacoes = st.text_area("Observações", value=obs_inicial, key=chave_obs, height=150 if obs_inicial else None)

        c1, c2 = st.columns(2)
        with c1:
            if st.form_submit_button("💾 Salvar", type="primary", use_container_width=True):
                # ✨ NOVO: Validar fase obrigatória
                if not processo or not data_fatal or not titulo or not fase:
                    st.error("Preencha processo, data fatal, título e fase!")
                elif data_interna and data_interna > data_fatal:
                    st.error("Prazo interno deve ser ≤ data fatal!")
                else:
                    # ===== PASSO 6: VERIFICAR DUPLICAÇÃO =====
                    df_prazos = carregar_prazos()
                    prazo_existe = df_prazos[
                        (df_prazos["processo"] == processo) &
                        (df_prazos["titulo"] == titulo) &
                        (~df_prazos["concluido"]) &
                        (~df_prazos["arquivado"])
                    ]

                    if not prazo_existe.empty:
                        data_venc = prazo_existe.iloc[0]["data_fatal"].strftime("%d/%m/%Y")
                        st.error(f"⚠️ Este prazo já existe! Vencimento: {data_venc}")
                    else:
                        # ✨ NOVO: Inserir prazo COM fase
                        inserir_prazo({
                            "tipo": tipo,
                            "titulo": titulo,
                            "processo": processo,
                            "cliente": cliente,
                            "responsavel": responsavel,
                            "fase": fase,  # ✨ NOVO
                            "data_fatal": data_fatal.isoformat(),
                            "data_interna": data_interna.isoformat() if data_interna else None,
                            "prioridade": prioridade,
                            "descricao": observacoes or None,
                            "arquivado": False,
                        })

                        # ✨ NOVO: Atualizar fase do processo
                        atualizar_fase_processo(processo, fase)

                        st.session_state.form_v += 1
                        st.session_state.aviso = "✅ Prazo salvo com sucesso!"
                        st.rerun()
        with c2:
            if st.form_submit_button("🗑️ Limpar", use_container_width=True):
                st.session_state.form_v += 1
                st.rerun()

def dashboard_completo(df_prazos: pd.DataFrame, df_audiencias: pd.DataFrame, df_processos: pd.DataFrame) -> None:
    st.markdown("# 📊 DASHBOARD CONTROLADORIA")
    st.divider()

    st.session_state.setdefault("dashboard_filtro", None)

    if not df_prazos.empty:
        df_prazos = enriquecer(df_prazos)

    pend = df_prazos[~df_prazos["concluido"] & ~df_prazos["arquivado"]] if not df_prazos.empty else pd.DataFrame()
    vencidos = pend[pend["faixa"] == "Vencido"] if not pend.empty else pd.DataFrame()
    hoje_prazos = pend[pend["faixa"] == "Hoje"] if not pend.empty else pd.DataFrame()

    aud_agendadas = df_audiencias[df_audiencias["status"] == "Agendada"] if not df_audiencias.empty else pd.DataFrame()
    aud_realizadas = df_audiencias[df_audiencias["status"] == "Realizada"] if not df_audiencias.empty else pd.DataFrame()
    aud_canceladas = df_audiencias[df_audiencias["status"] == "Cancelada"] if not df_audiencias.empty else pd.DataFrame()


@st.cache_data(ttl=60, show_spinner=False)
def carregar_defesas() -> pd.DataFrame:
    try:
        resp = supabase().table(TABELA_DEFESAS).select("*").order("data_prazo").execute()
        if not resp.data:
            return pd.DataFrame(columns=COLUNAS_DEFESAS)
        df = pd.DataFrame(resp.data, columns=COLUNAS_DEFESAS)
        df["data_prazo"] = pd.to_datetime(df["data_prazo"], errors="coerce").dt.date
        df["data_protocolo"] = pd.to_datetime(df["data_protocolo"], errors="coerce").dt.date
        return df
    except Exception:
        st.warning("Tabela de defesas não encontrada. Execute o SQL de criação no Supabase.")
        return pd.DataFrame(columns=COLUNAS_DEFESAS)

def inserir_defesa(registro: dict) -> None:
    supabase().table(TABELA_DEFESAS).insert(registro).execute()
    carregar_defesas.clear()

def atualizar_defesa(id_defesa: int, campos: dict) -> None:
    supabase().table(TABELA_DEFESAS).update(campos).eq("id", id_defesa).execute()
    carregar_defesas.clear()

def excluir_defesa(id_defesa: int) -> None:
    supabase().table(TABELA_DEFESAS).delete().eq("id", id_defesa).execute()
    carregar_defesas.clear()


def sidebar_nova_audiencia(processos_df: pd.DataFrame) -> None:
    v = st.session_state.form_v

    processos_ativos = processos_df[processos_df["ativo"]].sort_values("numero")

    st.write("**Processo ou cliente** \\*")
    busca = st.text_input(
        "Digite o número do processo ou o nome do cliente",
        value="",
        placeholder="Ex: 5014993 ou HELENA",
        key=f"busca_proc_aud_{v}",
        label_visibility="collapsed"
    ).strip()

    processo = None
    autor = ""
    reu = ""

    if busca:
        # Busca por NOME do cliente ou da parte contrária (ignora maiúsculas e acentos)
        busca_sem_acentos = remover_acentos(busca)
        mascara_nome = (
            processos_ativos["cliente"].apply(remover_acentos).str.contains(busca_sem_acentos, na=False, regex=False) |
            processos_ativos["parte_contraria"].apply(remover_acentos).str.contains(busca_sem_acentos, na=False, regex=False)
        )

        # Busca por NÚMERO (com ou sem pontos e traços)
        mascara_numero = processos_ativos["numero"].fillna("").str.contains(busca, case=False, regex=False)
        digitos = re.sub(r"\D", "", busca)
        if len(digitos) >= 3:
            mascara_numero = mascara_numero | processos_ativos["numero"].fillna("").str.replace(r"\D", "", regex=True).str.contains(digitos, regex=False)

        processos_filtrados = processos_ativos[mascara_nome | mascara_numero]

        if not processos_filtrados.empty:
            st.caption(f"📋 {len(processos_filtrados)} processo(s) encontrado(s):")

            clientes_por_numero = dict(zip(processos_filtrados["numero"], processos_filtrados["cliente"]))
            processo = st.selectbox(
                "Selecione:",
                options=processos_filtrados["numero"].values,
                format_func=lambda x: f"{x} — {clientes_por_numero.get(x, '')}",
                index=0,
                label_visibility="collapsed",
                key=f"sel_proc_aud_{v}"
            )
        else:
            st.warning(f"❌ Nenhum processo encontrado com '{busca}'")

    if processo:
        autor = processos_ativos[processos_ativos["numero"] == processo]["cliente"].values[0]
        reu = processos_ativos[processos_ativos["numero"] == processo]["parte_contraria"].values[0]

        col1, col2 = st.columns(2)
        with col1:
            st.markdown(f"**Autor**")
            st.markdown(f"### **{autor}**")
        with col2:
            st.markdown(f"**Réu**")
            st.markdown(f"### **{reu}**")

        st.success(f"✅ Processo selecionado: **{processo}**")

    with st.form(f"cad_aud_{v}"):
        col1, col2 = st.columns(2)
        with col1:
            data = col1.date_input("Data *", value=None, format="DD/MM/YYYY", key=f"aud_data_{v}")
        with col2:
            sala = col2.text_input("Sala (Local) *", value="", placeholder="Ex: Sala 101", key=f"aud_sala_{v}")

        col1, col2 = st.columns(2)
        with col1:
            hora_ini = col1.time_input("Hora Início *", key=f"aud_hora_ini_{v}")
        with col2:
            hora_fim = col2.time_input("Hora Término *", key=f"aud_hora_fim_{v}")

        col1, col2 = st.columns(2)
        with col1:
            formato = col1.selectbox("Formato *", FORMATOS_AUDIENCIA, index=0, key=f"aud_formato_{v}")
        with col2:
            tipo = col2.selectbox("Tipo *", TIPOS_AUDIENCIA, index=0, key=f"aud_tipo_{v}")

        responsavel = st.radio("Responsável *", RESPONSAVEIS, horizontal=True, key=f"aud_resp_{v}")

        obs = st.text_area("Observações", value="", placeholder="Ex: Traz documentação, etc...", key=f"aud_obs_{v}")

        c1, c2 = st.columns(2)
        with c1:
            if st.form_submit_button("💾 Salvar", type="primary", use_container_width=True):
                if not processo or not data or not sala or not hora_ini or not hora_fim:
                    st.error("Preencha todos os campos obrigatórios!")
                elif hora_ini >= hora_fim:
                    st.error("Hora início deve ser menor que hora término!")
                else:
                    inserir_audiencia({
                        "processo": processo,
                        "autor": autor,
                        "reu": reu,
                        "sala": sala,
                        "data_audiencia": data.isoformat(),
                        "hora_inicio": hora_ini.isoformat(),
                        "hora_termino": hora_fim.isoformat(),
                        "formato": formato,
                        "tipo": tipo,
                        "status": "Agendada",
                        "observacoes": obs or None,
                        "responsavel": responsavel
                    })
                    st.session_state.form_v += 1
                    st.session_state.aviso = "✅ Audiência salva com sucesso!"
                    st.rerun()
        with c2:
            if st.form_submit_button("🗑️ Limpar", use_container_width=True):
                st.session_state.form_v += 1
                st.rerun()

def sidebar_nova_defesa(processos_df: pd.DataFrame) -> None:
    v = st.session_state.form_v

    processos_ativos = processos_df[processos_df["ativo"]].sort_values("numero")

    st.write("**Processo ou cliente** \\*")
    busca = st.text_input(
        "Digite o número do processo ou o nome do cliente",
        value="",
        placeholder="Ex: 5014993 ou HELENA",
        key=f"busca_proc_def_{v}",
        label_visibility="collapsed"
    ).strip()

    processo = None
    cliente = ""

    if busca:
        # Busca por NOME do cliente (ignora maiúsculas e acentos)
        busca_sem_acentos = remover_acentos(busca)
        mascara_nome = processos_ativos["cliente"].apply(remover_acentos).str.contains(busca_sem_acentos, na=False, regex=False)

        # Busca por NÚMERO (com ou sem pontos e traços)
        mascara_numero = processos_ativos["numero"].fillna("").str.contains(busca, case=False, regex=False)
        digitos = re.sub(r"\D", "", busca)
        if len(digitos) >= 3:
            mascara_numero = mascara_numero | processos_ativos["numero"].fillna("").str.replace(r"\D", "", regex=True).str.contains(digitos, regex=False)

        processos_filtrados = processos_ativos[mascara_nome | mascara_numero]

        if not processos_filtrados.empty:
            st.caption(f"📋 {len(processos_filtrados)} processo(s) encontrado(s):")

            clientes_por_numero = dict(zip(processos_filtrados["numero"], processos_filtrados["cliente"]))
            processo = st.selectbox(
                "Selecione:",
                options=processos_filtrados["numero"].values,
                format_func=lambda x: f"{x} — {clientes_por_numero.get(x, '')}",
                index=0,
                label_visibility="collapsed",
                key=f"sel_proc_def_{v}"
            )
        else:
            st.warning(f"❌ Nenhum processo cadastrado com '{busca}'. Cadastre o processo primeiro em ⚖️ Novo Processo e depois lance a defesa aqui.")

    if processo:
        cliente = processos_ativos[processos_ativos["numero"] == processo]["cliente"].values[0]

        col1, col2 = st.columns(2)
        with col1:
            st.markdown(f"**Cliente**")
            st.markdown(f"### **{cliente}**")
        with col2:
            st.markdown(f"**Processo**")
            st.markdown(f"### **{processo}**")

        st.success(f"✅ Processo selecionado: **{processo}**")

    with st.form(f"cad_def_{v}"):
        col1, col2 = st.columns(2)
        with col1:
            tipo_defesa = col1.selectbox("Tipo de Defesa *", TIPOS_DEFESA, index=0, key=f"def_tipo_{v}")
        with col2:
            responsavel = col2.radio("Responsável *", RESPONSAVEIS, horizontal=True, key=f"def_resp_{v}")

        data_prazo = st.date_input("Data Fatal *", value=None, format="DD/MM/YYYY", key=f"def_data_{v}")

        descricao = st.text_area("Descrição", value="", placeholder="Ex: contestação sobre a preliminar de...", key=f"def_desc_{v}", height=100)

        status = st.selectbox("Status", STATUS_DEFESA, index=0, key=f"def_status_{v}")

        observacoes = st.text_area("Observações", value="", placeholder="Observações adicionais...", key=f"def_obs_{v}")

        c1, c2 = st.columns(2)
        with c1:
            if st.form_submit_button("💾 Salvar", type="primary", use_container_width=True):
                if not processo or not data_prazo or not tipo_defesa:
                    st.error("Preencha todos os campos obrigatórios!")
                else:
                    inserir_defesa({
                        "processo": processo,
                        "cliente": cliente,
                        "tipo_defesa": tipo_defesa,
                        "descricao": descricao or None,
                        "data_prazo": data_prazo.isoformat(),
                        "status": status,
                        "observacoes": observacoes or None,
                        "responsavel": responsavel,
                    })
                    st.session_state.form_v += 1
                    st.session_state.aviso = "✅ Defesa salva com sucesso!"
                    st.rerun()
        with c2:
            if st.form_submit_button("🗑️ Limpar", use_container_width=True):
                st.session_state.form_v += 1
                st.rerun()

def sidebar_demanda_admin() -> None:
    v = st.session_state.form_v

    st.write("**Demanda Administrativa** \\*")
    st.caption("Solicitações a clientes, colegas ou tarefas administrativas sem processo associado")

    with st.form(f"cad_admin_{v}"):
        cliente_colega = st.text_input("Cliente / Colega / Área *", value="", placeholder="Ex: Cliente ABC ou Dr. João", key=f"admin_cliente_{v}")

        descricao = st.text_area("Descrição da Demanda *", value="", placeholder="O que precisa ser feito?", key=f"admin_desc_{v}", height=100)

        col1, col2 = st.columns(2)
        with col1:
            data_requisicao = col1.date_input("Data Requisição *", value=None, format="DD/MM/YYYY", key=f"admin_data_req_{v}")
        with col2:
            data_prazo = col2.date_input("Data Prazo *", value=None, format="DD/MM/YYYY", key=f"admin_data_prazo_{v}")

        responsavel = st.radio("Responsável *", RESPONSAVEIS, horizontal=True, key=f"admin_resp_{v}")

        prioridade = st.select_slider("Prioridade", PRIORIDADES, value="Normal", key=f"admin_prior_{v}")

        observacoes = st.text_area("Observações", value="", placeholder="Detalhes adicionais...", key=f"admin_obs_{v}")

        c1, c2 = st.columns(2)
        with c1:
            if st.form_submit_button("💾 Salvar", type="primary", use_container_width=True):
                if not cliente_colega or not descricao or not data_requisicao or not data_prazo:
                    st.error("Preencha todos os campos obrigatórios!")
                elif data_requisicao > data_prazo:
                    st.error("Data de requisição deve ser menor ou igual ao prazo!")
                else:
                    inserir_prazo({
                        "tipo": "Admin",
                        "titulo": f"[ADMIN] {cliente_colega}",
                        "processo": None,
                        "cliente": cliente_colega,
                        "responsavel": responsavel,
                        "data_fatal": data_prazo.isoformat(),
                        "data_interna": data_requisicao.isoformat(),
                        "prioridade": prioridade,
                        "descricao": descricao or None,
                        "arquivado": False,
                    })
                    st.session_state.form_v += 1
                    st.session_state.aviso = "✅ Demanda administrativa salva com sucesso!"
                    st.rerun()
        with c2:
            if st.form_submit_button("🗑️ Limpar", use_container_width=True):
                st.session_state.form_v += 1
                st.rerun()

def _so_digitos(texto) -> str:
    """Mantém apenas os números (ignora pontos, traços e espaços)."""
    if pd.isna(texto):
        return ""
    return re.sub(r"\D", "", str(texto))

def gerenciar_processos(df_processos: pd.DataFrame, df_prazos: pd.DataFrame) -> None:
    """
    Aba Processos:
    - Sem busca: mostra apenas o TOTAL de processos cadastrados (sem listar).
    - Com busca (nome do cliente ou número): lista só os processos encontrados,
      expansíveis, com a situação atual e os prazos de cada um.
    """

    if df_processos.empty:
        st.info("Nenhum processo cadastrado.")
        return

    processos_ativos = df_processos[df_processos["ativo"]].copy()

    if processos_ativos.empty:
        st.info("Nenhum processo ativo.")
        return

    processos_unicos = processos_ativos.drop_duplicates(subset=["numero"], keep="first").sort_values("numero")
    total_processos = len(processos_unicos)

    col1, col2 = st.columns([3, 1])
    with col1:
        busca = st.text_input(
            "🔍 Buscar por número de processo ou nome do cliente:",
            placeholder="Ex: 5014993 ou HELENA",
            key="busca_processo",
            label_visibility="collapsed"
        ).strip()

    processos_filtrados = processos_unicos.iloc[0:0]

    if busca:
        # Busca por NOME (ignora maiúsculas e acentos)
        busca_sem_acentos = remover_acentos(busca)
        mascara_nome = processos_unicos["cliente"].apply(remover_acentos).str.contains(
            busca_sem_acentos, na=False, regex=False
        )

        # Busca por NÚMERO (com ou sem pontuação)
        mascara_numero = processos_unicos["numero"].fillna("").str.contains(
            busca, case=False, na=False, regex=False
        )
        digitos = _so_digitos(busca)
        if len(digitos) >= 3:
            mascara_numero = mascara_numero | processos_unicos["numero"].apply(_so_digitos).str.contains(
                digitos, na=False, regex=False
            )

        processos_filtrados = processos_unicos[mascara_nome | mascara_numero]

    with col2:
        if busca:
            st.metric("Resultados", len(processos_filtrados))
        else:
            st.metric("Total de processos", total_processos)

    # ===== RELATÓRIO DE PAPÉIS INCOMPLETOS (Apenas se não estiver buscando) =====
    if not busca:
        try:
            relatorio = []
            for idx, proc in processos_unicos.iterrows():
                papel_cli = proc.get("papel_cliente", "").strip() if pd.notna(proc.get("papel_cliente")) else ""
                papel_parte = proc.get("papel_parte", "").strip() if pd.notna(proc.get("papel_parte")) else ""

                # Mostrar apenas os incompletos
                if not (papel_cli and papel_parte):
                    relatorio.append({
                        "Status": "⚠️ INCOMPLETO",
                        "Nº Processo": proc["numero"],
                        "Cliente": proc["cliente"][:30],
                        "Papel Cliente": papel_cli or "—",
                        "Papel Parte": papel_parte or "—",
                    })

            df_relatorio = pd.DataFrame(relatorio) if relatorio else pd.DataFrame()
            incompletos = len(relatorio)

            # Mostrar apenas se houver incompletos
            if incompletos > 0:
                st.warning(f"⚠️ Você tem **{incompletos} processo(s)** para preencher os papéis!")
                st.dataframe(df_relatorio, use_container_width=True, hide_index=True, key="tbl_relatorio_proc")
                st.caption("👇 Procure cada processo abaixo e preencha os papéis")
            else:
                st.success("✅ Todos com papéis preenchidos! 🎉")

        except Exception as e:
            print(f"[ERRO] Relatório: {e}")

    # ===== SEM BUSCA: NÃO LISTA NADA =====
    if not busca:
        st.caption("🔎 Digite o número do processo ou o nome do cliente para consultar como ele está agora.")
        return

    if processos_filtrados.empty:
        st.warning(f"❌ Nenhum processo encontrado com '{busca}'")
        return

    st.caption("Clique para expandir e ver todos os prazos do processo:")

    # Se só encontrou um processo, já abre direto
    abrir_unico = len(processos_filtrados) == 1

    for idx, proc in processos_filtrados.iterrows():
        todos_prazos = df_prazos[df_prazos["processo"] == proc["numero"]]
        prazos_abertos = todos_prazos[~todos_prazos["concluido"] & ~todos_prazos["arquivado"]]
        prazos_concluidos = todos_prazos[todos_prazos["concluido"]]
        prazos_arquivados = todos_prazos[todos_prazos["arquivado"]]

        qtd_abertos = len(prazos_abertos)
        qtd_concluidos = len(prazos_concluidos)
        qtd_arquivados = len(prazos_arquivados)

        titulo_expander = f"**{proc['numero']}** | {proc['cliente']} | 📋 {qtd_abertos} ✅ {qtd_concluidos} 📦 {qtd_arquivados}"

        # Verificar se este é o processo que deve abrir automaticamente
        abrir_automatico = abrir_unico or proc["numero"] == st.session_state.get("processo_abrir_automatico", None)

        with st.expander(titulo_expander, expanded=abrir_automatico):

            with st.expander("📋 Informações & Edição do Processo", expanded=True):
                col1, col2 = st.columns(2)

                with col1:
                    st.markdown("**Informações:**")
                    st.write(f"🔹 **Nº Processo:** `{proc['numero']}`")
                    st.write(f"👤 **Cliente:** {proc['cliente']}")
                    st.write(f"⚔️ **Parte Adversária:** {proc['parte_contraria']}")
                    # Exibir fase atual
                    fase_atual = proc.get("fase", "Não definida")
                    st.write(f"📊 **Fase:** {fase_atual}")
                    if proc["descricao"]:
                        st.write(f"📌 **Descrição:** {proc['descricao']}")

                with col2:
                    st.markdown("**Editar:**")
                    with st.form(f"edit_{proc['id']}", clear_on_submit=False):
                        # ===== CLIENTE E PAPEL =====
                        col_cli1, col_cli2 = st.columns(2)
                        with col_cli1:
                            novo_cliente = st.text_input("Cliente", value=proc["cliente"], key=f"cli_{proc['id']}")
                        with col_cli2:
                            papel_cliente_atual = proc.get("papel_cliente", "Autor")
                            novo_papel_cliente = st.selectbox(
                                "Papel",
                                PAPEIS_PROCESSO,
                                index=(PAPEIS_PROCESSO.index(papel_cliente_atual) if papel_cliente_atual in PAPEIS_PROCESSO else 0),
                                key=f"papel_cli_{proc['id']}"
                            )

                        # ===== PARTE ADVERSÁRIA E PAPEL =====
                        col_parte1, col_parte2 = st.columns(2)
                        with col_parte1:
                            nova_parte = st.text_input("Parte Adversária", value=proc["parte_contraria"], key=f"parte_{proc['id']}")
                        with col_parte2:
                            papel_parte_atual = proc.get("papel_parte", "Réu")
                            novo_papel_parte = st.selectbox(
                                "Papel",
                                PAPEIS_PROCESSO,
                                index=(PAPEIS_PROCESSO.index(papel_parte_atual) if papel_parte_atual in PAPEIS_PROCESSO else 1),
                                key=f"papel_parte_{proc['id']}"
                            )

                        # ===== SELETOR DE FASE =====
                        fase_atual = proc.get("fase", FASES_PROCESSO[0])
                        # Se a fase atual não está na lista (caso legado), usa a primeira opção
                        try:
                            fase_index = FASES_PROCESSO.index(fase_atual)
                        except ValueError:
                            fase_index = 0

                        nova_fase = st.selectbox(
                            "Fase do Processo",
                            FASES_PROCESSO,
                            index=fase_index,
                            key=f"fase_{proc['id']}"
                        )

                        nova_desc = st.text_area("Descrição", value=proc["descricao"] or "", height=80, key=f"desc_{proc['id']}")

                        if st.form_submit_button("💾 Salvar Alterações", type="primary", use_container_width=True):
                            campos_update = {
                                "cliente": novo_cliente,
                                "parte_contraria": nova_parte,
                                "fase": nova_fase,
                                "descricao": nova_desc or None,
                                "papel_cliente": novo_papel_cliente,
                                "papel_parte": novo_papel_parte,
                            }

                            try:
                                atualizar_processo(proc["id"], campos_update)
                                carregar_processos.clear()  # 🔄 Limpar cache para recarregar dados novos
                                st.success("✅ Processo atualizado!")
                                st.rerun()
                            except Exception as e:
                                # Se falhar, tenta sem os campos de papel
                                if "papel_cliente" in str(e) or "papel_parte" in str(e):
                                    campos_compativel = {
                                        "cliente": novo_cliente,
                                        "parte_contraria": nova_parte,
                                        "fase": nova_fase,
                                        "descricao": nova_desc or None
                                    }
                                    try:
                                        atualizar_processo(proc["id"], campos_compativel)
                                        carregar_processos.clear()  # 🔄 Limpar cache para recarregar dados novos
                                        st.success("✅ Processo atualizado (sem os campos de papel)")
                                        st.rerun()
                                    except Exception as e2:
                                        st.error(f"❌ Erro: {str(e2)}")
                                else:
                                    st.error(f"❌ Erro ao atualizar: {str(e)}")

            # ===== EXCLUIR PROCESSO (apaga também os prazos vinculados, com confirmação) =====
            chave_conf_excl = f"conf_excl_proc_{proc['id']}"
            qtd_vinc = len(todos_prazos)
            if not st.session_state.get(chave_conf_excl):
                if st.button("🗑️ Excluir este processo", key=f"btn_excl_proc_{proc['id']}"):
                    st.session_state[chave_conf_excl] = True
                    st.rerun()
            else:
                if qtd_vinc > 0:
                    st.error(f"🔴 Este processo tem {qtd_vinc} prazo(s) vinculado(s). Ao confirmar, o processo E ESSES PRAZOS serão apagados DEFINITIVAMENTE.")
                else:
                    st.error("🔴 ATENÇÃO: excluir o processo é permanente!")
                col_sim, col_nao = st.columns(2)
                with col_sim:
                    if st.button("🗑️ SIM, excluir", type="primary", use_container_width=True, key=f"sim_excl_proc_{proc['id']}"):
                        try:
                            excluir_processo(proc["id"], proc["numero"], apagar_prazos=qtd_vinc > 0)
                            st.session_state.pop(chave_conf_excl, None)
                            st.success("✅ Processo excluído!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"❌ Erro ao excluir: {str(e)}")
                with col_nao:
                    if st.button("❌ NÃO, cancelar", use_container_width=True, key=f"nao_excl_proc_{proc['id']}"):
                        st.session_state.pop(chave_conf_excl, None)
                        st.rerun()

            st.divider()

            tab_abertos, tab_concluidos, tab_arquivados = st.tabs([
                f"📋 Em Aberto ({qtd_abertos})",
                f"✅ Concluídos ({qtd_concluidos})",
                f"📦 Arquivados ({qtd_arquivados})"
            ])

            with tab_abertos:
                st.button(
                    "➕ Lançar Prazo",
                    key=f"lancar_prazo_{proc['id']}",
                    type="primary",
                    use_container_width=True,
                    on_click=definir_lancar_prazo,
                    args=(proc["numero"],),
                )

                if prazos_abertos.empty:
                    st.info("✅ Nenhum prazo em aberto!")
                else:
                    prazos_abertos = enriquecer(prazos_abertos.copy()).sort_values("dias_uteis")

                    for p_idx, prazo in prazos_abertos.iterrows():
                        mostra_card_prazo(prazo, df_processos, prefix=f"proc_{proc['id']}_abertos")

            with tab_concluidos:
                if prazos_concluidos.empty:
                    st.info("Nenhum prazo concluído ainda.")
                else:
                    prazos_concluidos = enriquecer(prazos_concluidos.copy()).sort_values("data_fatal", ascending=False)

                    for p_idx, prazo in prazos_concluidos.iterrows():
                        mostra_card_prazo(prazo, df_processos, prefix=f"proc_{proc['id']}_concluidos")

            with tab_arquivados:
                if prazos_arquivados.empty:
                    st.info("Nenhum prazo arquivado.")
                else:
                    prazos_arquivados = enriquecer(prazos_arquivados.copy()).sort_values("data_fatal", ascending=False)

                    for p_idx, prazo in prazos_arquivados.iterrows():
                        mostra_card_prazo(prazo, df_processos, prefix=f"proc_{proc['id']}_arquivados")

def mostra_card_prazo(prazo, df_processos: pd.DataFrame = None, prefix: str = "") -> None:
    with st.container(border=True):
        # ===== BUSCAR PARTE CONTRÁRIA =====
        parte_contraria = ""
        if df_processos is not None and not df_processos.empty and prazo.get('processo'):
            proc = df_processos[df_processos['numero'] == prazo['processo']]
            if not proc.empty:
                parte_contraria = proc.iloc[0]['parte_contraria']

        col1, col2, col3, col4 = st.columns([0.8, 2, 1.2, 0.8])

        with col1:
            st.markdown(f"### {prazo['situacao']}")

        with col2:
            st.markdown(f"**{prazo['titulo']}**")
            st.caption(f"👤 {prazo['responsavel']}")
            if parte_contraria:
                st.caption(f"⚔️ {parte_contraria[:30]}")

        with col3:
            data_interna_str = prazo['data_interna'].strftime("%d/%m") if pd.notna(prazo['data_interna']) else "—"
            data_fatal_str = prazo['data_fatal'].strftime("%d/%m/%Y")
            st.text(f"📌 {data_interna_str}\n🔚 {data_fatal_str}")

        with col4:
            prioridade_emoji = {"Alta": "🔴", "Normal": "🟡", "Baixa": "🟢"}
            emoji = prioridade_emoji.get(prazo['prioridade'], '⚪')
            st.markdown(f"**{emoji}**\n{prazo['prioridade']}")

        if prazo['descricao']:
            st.divider()
            st.markdown(f"**📝 Observações:**")
            st.caption(prazo['descricao'])

        st.divider()

        # ===== AÇÕES BASEADAS NO STATUS =====
        key_prefix = f"{prefix}_" if prefix else ""

        if not prazo.get("concluido"):
            # PRAZO ABERTO - Mostrar botão para marcar como concluído
            col_space, col_btn = st.columns([3, 1])
            with col_btn:
                if st.button("✅ Marcar Concluído", key=f"{key_prefix}btn_marcar_conc_{prazo['id']}", use_container_width=True):
                    st.session_state[f"{key_prefix}marcar_concluido_{prazo['id']}"] = True

            # FORMULÁRIO para marcar como concluído
            if st.session_state.get(f"{key_prefix}marcar_concluido_{prazo['id']}", False):
                st.info("📅 **Marcar Prazo como Concluído**")
                st.caption("Selecione a data em que este prazo foi concluído:")
                with st.form(f"{key_prefix}form_marcar_conc_{prazo['id']}"):
                    data_conclusao = st.date_input(
                        "Data de conclusão",
                        value=hoje(),
                        format="DD/MM/YYYY",
                        key=f"{key_prefix}input_marcar_conc_{prazo['id']}"
                    )
                    col_salvar, col_cancelar = st.columns(2)
                    with col_salvar:
                        if st.form_submit_button("✅ Confirmar Conclusão", type="primary", use_container_width=True):
                            data_iso = dt.datetime.combine(data_conclusao, dt.time(12, 0)).replace(tzinfo=TZ).isoformat()
                            atualizar_campos({prazo['id']: {"concluido": True, "concluido_em": data_iso}})
                            carregar_prazos.clear()
                            st.session_state[f"{key_prefix}marcar_concluido_{prazo['id']}"] = False
                            st.success(f"✅ Marcado como concluído em {data_conclusao.strftime('%d/%m/%Y')}!")
                            st.rerun()
                    with col_cancelar:
                        if st.form_submit_button("❌ Cancelar", use_container_width=True):
                            st.session_state[f"{key_prefix}marcar_concluido_{prazo['id']}"] = False
                            st.rerun()
        else:
            # PRAZO CONCLUÍDO - Mostrar data de conclusão com botão editar
            col_data, col_btn = st.columns([3, 1])
            with col_data:
                if pd.notna(prazo.get("concluido_em")):
                    data_conc = pd.Timestamp(prazo["concluido_em"]).strftime("%d/%m/%Y")
                    st.markdown(f"✅ **Concluído em:** {data_conc}")
                else:
                    st.markdown(f"✅ **Concluído em:** (sem data)")
            with col_btn:
                if st.button("✏️ Editar", key=f"{key_prefix}btn_editar_data_{prazo['id']}", use_container_width=True):
                    st.session_state[f"{key_prefix}editar_data_conclusao_{prazo['id']}"] = True

            # FORMULÁRIO para editar data de conclusão
            if st.session_state.get(f"{key_prefix}editar_data_conclusao_{prazo['id']}", False):
                st.info("📅 **Corrigir Data de Conclusão**")
                if pd.notna(prazo.get("concluido_em")):
                    data_atual = pd.Timestamp(prazo["concluido_em"]).date()
                else:
                    data_atual = hoje()
                with st.form(f"{key_prefix}form_editar_data_{prazo['id']}"):
                    nova_data = st.date_input(
                        "Selecione a data correta",
                        value=data_atual,
                        format="DD/MM/YYYY",
                        key=f"{key_prefix}input_data_{prazo['id']}"
                    )
                    col_salvar, col_cancelar = st.columns(2)
                    with col_salvar:
                        if st.form_submit_button("✅ Salvar", type="primary", use_container_width=True):
                            data_iso = dt.datetime.combine(nova_data, dt.time(12, 0)).replace(tzinfo=TZ).isoformat()
                            atualizar_campos({prazo['id']: {"concluido_em": data_iso}})
                            carregar_prazos.clear()
                            st.session_state[f"{key_prefix}editar_data_conclusao_{prazo['id']}"] = False
                            st.success(f"✅ Data atualizada para {nova_data.strftime('%d/%m/%Y')}!")
                            st.rerun()
                    with col_cancelar:
                        if st.form_submit_button("❌ Cancelar", use_container_width=True):
                            st.session_state[f"{key_prefix}editar_data_conclusao_{prazo['id']}"] = False
                            st.rerun()

def tabela_audiencias(df: pd.DataFrame, prefix: str = "main") -> None:
    if df.empty:
        st.info("Nenhuma audiência cadastrada.")
        return

    df_vis = df.copy()

    modal_key_aberta = f"aud_modal_{prefix}_aberta"
    modal_key_id = f"aud_modal_{prefix}_id"
    modal_key_modo = f"aud_modal_{prefix}_modo"

    st.session_state.setdefault(modal_key_aberta, False)
    st.session_state.setdefault(modal_key_id, None)
    st.session_state.setdefault(modal_key_modo, None)

    df_vis["data_fmt"] = df_vis["data_audiencia"].apply(lambda x: x.strftime("%d/%m/%Y") if pd.notna(x) else "")
    df_vis["hora_ini_fmt"] = df_vis["hora_inicio"].astype(str)
    df_vis["hora_fim_fmt"] = df_vis["hora_termino"].astype(str)

    colunas_vis = [
        "id", "processo", "autor", "reu", "sala", "data_fmt", "hora_ini_fmt", "hora_fim_fmt",
        "formato", "tipo", "status", "responsavel"
    ]

    vis = df_vis[colunas_vis].set_index("id").rename(columns={
        "data_fmt": "Data",
        "hora_ini_fmt": "Início",
        "hora_fim_fmt": "Término",
        "processo": "Nº Processo",
        "autor": "Autor",
        "reu": "Réu",
        "sala": "Sala",
        "formato": "Formato",
        "tipo": "Tipo",
        "status": "Status",
        "responsavel": "Responsável"
    })

    st.dataframe(vis, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("⚙️ Gerenciar Audiência")

    if df.empty:
        st.info("Nenhuma audiência ativa.")
        return

    col1, col2 = st.columns([2, 1])

    opcoes_display = ["📌 Selecione uma audiência..."]
    opcoes_ids = [None]

    for _, row in df.iterrows():
        opcoes_display.append(f"{row['processo']} | {row['data_audiencia'].strftime('%d/%m/%Y %H:%M')} | {row['sala']}")
        opcoes_ids.append(row['id'])

    id_sel_idx = col1.selectbox(
        "Clique na audiência para ver detalhes:",
        options=range(len(opcoes_display)),
        format_func=lambda x: opcoes_display[x],
        key=f"sel_audiencia_idx_{prefix}"
    )

    if col2.button("📂 Ver Detalhes", use_container_width=True, type="primary", key=f"btn_aud_det_{prefix}"):
        if st.session_state.get(f"sel_audiencia_idx_{prefix}", 0) > 0:
            id_sel = opcoes_ids[st.session_state.get(f"sel_audiencia_idx_{prefix}", 0)]
            st.session_state[modal_key_id] = id_sel
            st.session_state[modal_key_modo] = "detalhes"
            st.session_state[modal_key_aberta] = True
            st.rerun()
        else:
            st.warning("⚠️ Selecione uma audiência primeiro!")

    if st.session_state.get(modal_key_aberta) and st.session_state.get(modal_key_id):
        id_audiencia = st.session_state[modal_key_id]
        audiencia = df[df["id"] == id_audiencia].iloc[0]

        st.divider()
        st.subheader(f"📅 {audiencia['processo']} - {audiencia['data_audiencia'].strftime('%d/%m/%Y')}")

        if st.session_state.get(modal_key_modo) == "detalhes":
            st.info("📋 Detalhes Completos da Audiência")

            col1, col2 = st.columns(2)
            col1.write(f"**Nº Processo:** {audiencia['processo']}")
            col2.write(f"**Sala:** {audiencia['sala']}")

            col1, col2 = st.columns(2)
            col1.write(f"**Autor:** {audiencia['autor']}")
            col2.write(f"**Réu:** {audiencia['reu']}")

            col1, col2 = st.columns(2)
            col1.write(f"**Data:** {audiencia['data_audiencia'].strftime('%d/%m/%Y')}")
            col2.write(f"**Horário:** {audiencia['hora_inicio']} às {audiencia['hora_termino']}")

            col1, col2 = st.columns(2)
            col1.write(f"**Formato:** {audiencia['formato']}")
            col2.write(f"**Tipo:** {audiencia['tipo']}")

            col1, col2 = st.columns(2)
            col1.write(f"**Status:** {audiencia['status']}")
            col2.write(f"**Responsável:** {audiencia['responsavel']}")

            if audiencia['observacoes']:
                st.divider()
                st.subheader("📌 Observações")
                st.info(audiencia['observacoes'])

            st.divider()
            st.subheader("⚙️ Ações")

            col1, col2, col3, col4 = st.columns(4)

            with col1:
                if st.button("✏️ Editar", use_container_width=True, type="secondary", key=f"btn_edit_aud_{prefix}_{id_audiencia}"):
                    st.session_state[modal_key_modo] = "editar"
                    st.rerun()

            with col2:
                if st.button("✅ Realizada", use_container_width=True, type="primary", key=f"btn_realizada_{prefix}_{id_audiencia}"):
                    atualizar_audiencia(id_audiencia, {"status": "Realizada"})
                    st.session_state.aviso = "✅ Audiência marcada como realizada!"
                    st.session_state[modal_key_aberta] = False
                    st.rerun()

            with col3:
                with st.popover("⏸️ Adiada", use_container_width=True):
                    motivo_adi = st.selectbox("Motivo", MOTIVOS_ADIAMENTO, key=f"motivo_adi_{prefix}_{id_audiencia}")
                    if st.button("Confirmar", type="primary", use_container_width=True, key=f"confirma_adi_{prefix}_{id_audiencia}"):
                        atualizar_audiencia(id_audiencia, {
                            "status": "Adiada",
                            "observacoes": _com_motivo(audiencia["observacoes"], motivo_adi),
                        })
                        st.session_state.aviso = "⏸️ Audiência marcada como adiada!"
                        st.session_state[modal_key_aberta] = False
                        st.rerun()

            with col4:
                if st.button("🗑️ Excluir", use_container_width=True, type="secondary", key=f"btn_excluir_{prefix}_{id_audiencia}"):
                    st.session_state[modal_key_modo] = "confirmar_excluir"
                    st.rerun()

            st.divider()
            col_fechar = st.columns([3, 1])
            with col_fechar[1]:
                if st.button("🔙 Fechar", use_container_width=True, type="secondary", key=f"btn_fechar_{prefix}_{id_audiencia}"):
                    st.session_state[modal_key_aberta] = False
                    st.rerun()

        elif st.session_state.get(modal_key_modo) == "editar":
            with st.form(f"form_edit_aud_{prefix}_{id_audiencia}"):
                col1, col2 = st.columns(2)
                with col1:
                    nova_data = st.date_input("Data", value=audiencia["data_audiencia"], format="DD/MM/YYYY", key=f"edit_data_aud_{prefix}_{id_audiencia}")
                with col2:
                    nova_sala = st.text_input("Sala", value=audiencia["sala"], key=f"edit_sala_{prefix}_{id_audiencia}")

                col1, col2 = st.columns(2)
                with col1:
                    nova_hora_ini = st.time_input("Hora Início", value=pd.to_datetime(audiencia["hora_inicio"]).time() if isinstance(audiencia["hora_inicio"], str) else audiencia["hora_inicio"], key=f"edit_hora_ini_{prefix}_{id_audiencia}")
                with col2:
                    nova_hora_fim = st.time_input("Hora Término", value=pd.to_datetime(audiencia["hora_termino"]).time() if isinstance(audiencia["hora_termino"], str) else audiencia["hora_termino"], key=f"edit_hora_fim_{prefix}_{id_audiencia}")

                col1, col2 = st.columns(2)
                with col1:
                    novo_formato = st.selectbox("Formato", FORMATOS_AUDIENCIA, index=FORMATOS_AUDIENCIA.index(audiencia["formato"]), key=f"edit_formato_{prefix}_{id_audiencia}")
                with col2:
                    # Audiências cadastradas antes da mudança podem ter tipos antigos: mantém o valor atual na lista
                    tipo_atual = audiencia["tipo"] or TIPOS_AUDIENCIA[0]
                    opcoes_tipo = TIPOS_AUDIENCIA if tipo_atual in TIPOS_AUDIENCIA else [tipo_atual] + TIPOS_AUDIENCIA
                    novo_tipo = st.selectbox("Tipo", opcoes_tipo, index=opcoes_tipo.index(tipo_atual), key=f"edit_tipo_{prefix}_{id_audiencia}")

                nova_obs = st.text_area("Observações", value=audiencia["observacoes"] or "", height=100, key=f"edit_obs_{prefix}_{id_audiencia}")

                c1, c2 = st.columns(2)
                with c1:
                    if st.form_submit_button("💾 Salvar", type="primary", use_container_width=True):
                        atualizar_audiencia(id_audiencia, {
                            "data_audiencia": nova_data.isoformat(),
                            "hora_inicio": nova_hora_ini.isoformat(),
                            "hora_termino": nova_hora_fim.isoformat(),
                            "sala": nova_sala,
                            "formato": novo_formato,
                            "tipo": novo_tipo,
                            "observacoes": nova_obs or None
                        })
                        st.session_state.aviso = "✅ Audiência atualizada!"
                        st.session_state[modal_key_aberta] = False
                        st.rerun()
                with c2:
                    if st.form_submit_button("❌ Cancelar", use_container_width=True):
                        st.session_state[modal_key_modo] = "detalhes"
                        st.rerun()

        elif st.session_state.get(modal_key_modo) == "confirmar_excluir":
            st.error("🔴 ATENÇÃO: Excluir é permanente!")
            st.write(f"**Processo:** {audiencia['processo']}")
            st.write(f"**Data:** {audiencia['data_audiencia'].strftime('%d/%m/%Y')} às {audiencia['hora_inicio']}")
            st.caption("⚠️ Esta ação NÃO pode ser desfeita!")
            c1, c2 = st.columns(2)
            with c1:
                if st.button("🗑️ SIM, Excluir", use_container_width=True, type="primary", key=f"btn_sim_excluir_{prefix}_{id_audiencia}"):
                    excluir_audiencia(id_audiencia)
                    st.session_state.aviso = "✅ Audiência excluída!"
                    st.session_state[modal_key_aberta] = False
                    st.rerun()
            with c2:
                if st.button("❌ NÃO, Cancelar", use_container_width=True, key=f"btn_nao_excluir_{prefix}_{id_audiencia}"):
                    st.session_state[modal_key_modo] = "detalhes"
                    st.rerun()

# ===== BUSCA INTELIGENTE E ROBUSTA =====
def remover_acentos(texto: str) -> str:
    """Remove acentos para busca mais robusta"""
    if pd.isna(texto):
        return ""
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFD', str(texto))
                   if unicodedata.category(c) != 'Mn').lower()

@st.dialog("✏️ Editar Prazo", width="large")
def janela_editar_prazo(id_prazo: int, df_prazos: pd.DataFrame, df_processos: pd.DataFrame) -> None:
    """Janela para corrigir um prazo lançado errado."""
    formulario_editar_prazo(id_prazo, df_prazos, df_processos)


def formulario_editar_prazo(id_prazo: int, df_prazos: pd.DataFrame, df_processos: pd.DataFrame, ao_cancelar=None) -> None:
    """Campos de edição de um prazo (usado nas janelas de edição e de consulta)."""
    encontrados = df_prazos[df_prazos["id"] == id_prazo]
    if encontrados.empty:
        st.warning("Este prazo não foi encontrado. Clique em 🔄 Recarregar Dados.")
        return
    prazo = encontrados.iloc[0]
    k = f"ed_{id_prazo}"

    # ===== BUSCAR PARTE CONTRÁRIA =====
    parte_contraria = ""
    if df_processos is not None and not df_processos.empty and prazo.get('processo'):
        proc = df_processos[df_processos['numero'] == prazo['processo']]
        if not proc.empty:
            parte_contraria = proc.iloc[0]['parte_contraria']

    # Exibir cabeçalho com cliente, processo e parte contrária
    header_text = f"👤 {prazo['cliente']}  ·  📌 {prazo['processo']}"
    if parte_contraria:
        header_text += f"  ·  ⚔️ {parte_contraria}"
    st.caption(header_text)

    # --- Processo (caso tenha sido lançado no processo errado) ---
    processos = df_processos[df_processos["ativo"]] if not df_processos.empty else df_processos
    numeros = list(dict.fromkeys(processos["numero"].astype(str))) if not processos.empty else []
    if prazo["processo"] not in numeros:
        numeros = [str(prazo["processo"])] + numeros
    clientes = dict(zip(df_processos["numero"].astype(str), df_processos["cliente"])) if not df_processos.empty else {}
    processo = st.selectbox(
        "Processo",
        numeros,
        index=numeros.index(str(prazo["processo"])),
        format_func=lambda n: f"{n} — {clientes.get(n, prazo['cliente'])}",
        key=f"{k}_proc",
    )

    # --- Título: pode digitar ou escolher um atalho (o atalho preenche o campo) ---
    st.session_state.setdefault(f"{k}_titulo", str(prazo["titulo"]))

    def _usar_atalho() -> None:
        escolhido = st.session_state.get(f"{k}_atalho")
        if escolhido in ATALHOS:
            st.session_state[f"{k}_titulo"] = ATALHOS[escolhido]

    st.selectbox(
        "Trocar o título por um atalho (opcional)",
        ["— manter o título abaixo —"] + list(ATALHOS.keys()),
        format_func=lambda c: c if c.startswith("—") else f"{c} — {ATALHOS[c]}",
        key=f"{k}_atalho",
        on_change=_usar_atalho,
    )
    titulo = st.text_input("Título *", key=f"{k}_titulo")

    c1, c2 = st.columns(2)
    tipo = c1.selectbox("Tipo", TIPOS, index=TIPOS.index(prazo["tipo"]) if prazo["tipo"] in TIPOS else 0, key=f"{k}_tipo")
    responsavel = c2.selectbox(
        "Responsável", RESPONSAVEIS,
        index=RESPONSAVEIS.index(prazo["responsavel"]) if prazo["responsavel"] in RESPONSAVEIS else 0,
        key=f"{k}_resp",
    )

    c3, c4 = st.columns(2)
    data_interna = c3.date_input(
        "Prazo Interno",
        value=prazo["data_interna"] if pd.notna(prazo["data_interna"]) else None,
        format="DD/MM/YYYY", key=f"{k}_interna",
    )
    data_fatal = c4.date_input("Data Fatal *", value=prazo["data_fatal"], format="DD/MM/YYYY", key=f"{k}_fatal")

    prioridade = st.select_slider(
        "Prioridade", PRIORIDADES,
        value=prazo["prioridade"] if prazo["prioridade"] in PRIORIDADES else "Normal",
        key=f"{k}_prio",
    )
    descricao_atual = prazo["descricao"] if isinstance(prazo["descricao"], str) else ""
    descricao = st.text_area("Observações", value=descricao_atual, key=f"{k}_desc")

    b1, b2 = st.columns(2)
    if b1.button("💾 Salvar alterações", type="primary", use_container_width=True, key=f"{k}_salvar"):
        if not titulo.strip():
            st.error("O título não pode ficar em branco.")
        elif not data_fatal:
            st.error("Informe a data fatal.")
        elif data_interna and data_interna > data_fatal:
            st.error("O prazo interno deve ser igual ou anterior à data fatal.")
        else:
            atualizar_prazo(int(id_prazo), {
                "processo": processo,
                "cliente": clientes.get(processo, prazo["cliente"]),
                "titulo": titulo.strip(),
                "tipo": tipo,
                "responsavel": responsavel,
                "data_interna": data_interna.isoformat() if data_interna else None,
                "data_fatal": data_fatal.isoformat(),
                "prioridade": prioridade,
                "descricao": descricao.strip() or None,
            })
            _limpar_janela_edicao(k)
            st.session_state.pop(f"ver_prazo_modo_{id_prazo}", None)
            st.session_state.aviso = "✅ Prazo corrigido!"
            st.rerun()
    if b2.button("Cancelar", use_container_width=True, key=f"{k}_cancelar"):
        _limpar_janela_edicao(k)
        if ao_cancelar:
            ao_cancelar()
        st.rerun()


def _limpar_janela_edicao(prefixo: str) -> None:
    for chave in [c for c in st.session_state if str(c).startswith(prefixo + "_")]:
        del st.session_state[chave]


@st.dialog("📂 Prazo", width="large")
def janela_ver_prazo(id_prazo: int, df_prazos: pd.DataFrame, df_processos: pd.DataFrame) -> None:
    """Consulta completa de um prazo, com opção de editar."""
    modo_chave = f"ver_prazo_modo_{id_prazo}"
    if st.session_state.get(modo_chave) == "editar":
        st.markdown("#### ✏️ Editando o prazo")
        formulario_editar_prazo(
            id_prazo, df_prazos, df_processos,
            ao_cancelar=lambda: st.session_state.pop(modo_chave, None),
        )
        return

    encontrados = df_prazos[df_prazos["id"] == id_prazo]
    if encontrados.empty:
        st.warning("Este prazo não foi encontrado. Clique em 🔄 Recarregar Dados.")
        return
    prazo = enriquecer(encontrados.copy()).iloc[0]

    parte = ""
    acao = ""
    if not df_processos.empty:
        proc = df_processos[df_processos["numero"] == prazo["processo"]]
        if not proc.empty:
            parte = proc.iloc[0]["parte_contraria"] or ""
            acao = proc.iloc[0]["descricao"] or ""

    st.markdown(f"### {prazo['titulo']}")
    st.markdown(f"**Situação:** {prazo['situacao']}  ·  **{int(prazo['dias_uteis'])}** dia(s) útil(eis)")

    c1, c2 = st.columns(2)
    c1.markdown(f"**👤 Cliente:** {prazo['cliente']}")
    c2.markdown(f"**⚔️ Parte contrária:** {parte or '—'}")
    c1.markdown(f"**📌 Processo:** `{prazo['processo']}`")
    c2.markdown(f"**⚖️ Ação:** {acao or '—'}")
    c1.markdown(f"**🗓️ Prazo interno:** {formatar_data_brasil(prazo['data_interna']) or '—'}")
    c2.markdown(f"**🔚 Data fatal:** {formatar_data_brasil(prazo['data_fatal'])}")
    c1.markdown(f"**👨‍⚖️ Responsável:** {prazo['responsavel']}")
    c2.markdown(f"**⚡ Prioridade:** {prazo['prioridade']}")
    st.markdown(f"**🏷️ Tipo:** {prazo['tipo']}")

    st.markdown("**📝 Observações:**")
    if isinstance(prazo["descricao"], str) and prazo["descricao"].strip():
        st.info(prazo["descricao"])
    else:
        st.caption("Sem observações.")

    b1, b2 = st.columns(2)
    if b1.button("✏️ Editar este prazo", type="primary", use_container_width=True, key=f"ver_editar_{id_prazo}"):
        st.session_state[modo_chave] = "editar"
        st.rerun(scope="fragment")
    if b2.button("Fechar", use_container_width=True, key=f"ver_fechar_{id_prazo}"):
        st.rerun()


def dashboard_cards_hierarquico(df_prazos: pd.DataFrame, df_audiencias: pd.DataFrame, df_processos: pd.DataFrame = None, df_pericias: pd.DataFrame = None) -> None:
    """
    PASSO 2: Visão Cards Hierárquica
    PASSO 3: Integração com Modal de Ficha Integral
    Agrupa prazos, audiências e perícias por cliente em cards aninhados.
    """
    if df_processos is None:
        df_processos = pd.DataFrame()
    if df_pericias is None:
        df_pericias = pd.DataFrame()
    st.markdown("# 📌 Visão Cards")
    st.caption("🎯 Organize seus dados por cliente com cards hierárquicos")

    # Enriquecer prazos com cores
    if not df_prazos.empty:
        df_prazos = enriquecer(df_prazos)

    # ===== PRAZOS EM ABERTO, DO VENCIMENTO MAIS PRÓXIMO PARA O MAIS DISTANTE =====
    if df_prazos.empty:
        prazos_em_aberto = df_prazos
    else:
        prazos_em_aberto = df_prazos[~df_prazos["arquivado"] & ~df_prazos["concluido"]].sort_values("data_fatal")

    # ===== AUDIÊNCIAS PROGRAMADAS (futuras, não realizadas nem canceladas), EM ORDEM DE DATA E HORA =====
    if df_audiencias.empty:
        df_aud_ativas = df_audiencias
    else:
        hoje_data = pd.Timestamp.now(tz="America/Sao_Paulo").date()
        df_aud_ativas = df_audiencias[
            (df_audiencias["status"] != "Realizada") &
            (df_audiencias["status"] != "Cancelada") &
            (pd.to_datetime(df_audiencias["data_audiencia"]).dt.date >= hoje_data)
        ].copy()
        df_aud_ativas["_ordem_hora"] = df_aud_ativas["hora_inicio"].astype(str)
        df_aud_ativas = df_aud_ativas.sort_values(["data_audiencia", "_ordem_hora"])

    col_prazos, col_audiencias = st.columns(2, gap="large")

    # ===== SEÇÃO PRAZOS =====
    with col_prazos:
        with st.expander(f"📋 **PRAZOS** · {len(prazos_em_aberto)} em aberto", expanded=True):
            if prazos_em_aberto.empty:
                st.info("✅ Nenhum prazo em aberto.")
            else:
                # ===== ORDENAR CLIENTES POR DATA FATAL MAIS PRÓXIMA =====
                clientes_com_datas = []
                for cliente in prazos_em_aberto["cliente"].dropna().unique():
                    prazos_cliente = prazos_em_aberto[prazos_em_aberto["cliente"] == cliente]
                    data_proxima = prazos_cliente["data_fatal"].min()
                    clientes_com_datas.append((cliente, data_proxima, prazos_cliente))

                # Ordenar clientes pela data mais próxima
                clientes_com_datas.sort(key=lambda x: x[1])

                for cliente, _, prazos_abertos in clientes_com_datas:
                    qtd_abertos = len(prazos_abertos)
                    proximo = prazos_abertos.iloc[0]["data_fatal"].strftime("%d/%m")

                    # Só mostrar card se houver prazos abertos
                    if qtd_abertos > 0:
                        with st.expander(f"👤 **{cliente}** | 📋 {qtd_abertos} | 🔚 próximo: {proximo}"):
                            st.markdown("**📋 Prazos Pendentes:**")
                            cols = st.columns(2, gap="small")

                            for idx, (_, prazo) in enumerate(prazos_abertos.iterrows()):
                                col = cols[idx % 2]
                                with col:
                                    cor_fundo, emoji_status, texto_urgencia = _definir_cor_prazo(prazo)

                                    # ===== BUSCAR PARTE CONTRÁRIA =====
                                    parte_contraria = ""
                                    if not df_processos.empty and prazo['processo']:
                                        proc = df_processos[df_processos['numero'] == prazo['processo']]
                                        if not proc.empty:
                                            parte_contraria = proc.iloc[0]['parte_contraria']

                                    with st.container(border=True):
                                        st.markdown(f"<div style='font-size: 16px;'>{emoji_status}</div>", unsafe_allow_html=True)
                                        st.markdown(f"<b style='font-size: 13px;'>{prazo['titulo'][:30]}</b>", unsafe_allow_html=True)
                                        st.markdown(f"<small style='color: #888;'>👤 {cliente[:25]}</small>", unsafe_allow_html=True)
                                        if parte_contraria:
                                            st.markdown(f"<small style='color: #666;'>⚔️ {parte_contraria[:25]}</small>", unsafe_allow_html=True)
                                        st.markdown(f"<small style='color: #888;'>{prazo['data_fatal'].strftime('%d/%m')}</small>", unsafe_allow_html=True)
                                        st.markdown(f"<div style='background-color: {cor_fundo}; padding: 2px 4px; border-radius: 3px; text-align: center; font-size: 9px; font-weight: bold; color: white;'>{texto_urgencia[:8]}</div>", unsafe_allow_html=True)

                                        # PASSO 3: Botão para abrir modal do cliente
                                        if st.button("👁️ Ver Ficha", key=f"ficha_{prazo['id']}", use_container_width=True):
                                            st.session_state.modal_cliente = cliente
                                            st.rerun()

    # ===== SEÇÃO AUDIÊNCIAS =====
    with col_audiencias:
        with st.expander(f"📅 **AUDIÊNCIAS** · {len(df_aud_ativas)} agendada(s)", expanded=True):
            if df_audiencias.empty:
                st.info("Nenhuma audiência cadastrada.")
            else:
                if df_aud_ativas.empty:
                    st.info("✅ Nenhuma audiência programada!")
                else:
                    # ===== ORDENAR CLIENTES POR DATA DE AUDIÊNCIA MAIS PRÓXIMA =====
                    clientes_com_datas_aud = []
                    for cliente in df_aud_ativas["autor"].dropna().unique():
                        audiencias_cliente = df_aud_ativas[df_aud_ativas["autor"] == cliente]
                        data_proxima_aud = pd.to_datetime(audiencias_cliente["data_audiencia"]).min()
                        clientes_com_datas_aud.append((cliente, data_proxima_aud, audiencias_cliente))

                    # Ordenar clientes pela data mais próxima
                    clientes_com_datas_aud.sort(key=lambda x: x[1])

                    for cliente, _, audiencias_cliente in clientes_com_datas_aud:
                        qtd_audiencias = len(audiencias_cliente)
                        proxima = audiencias_cliente.iloc[0]["data_audiencia"].strftime("%d/%m")

                        # Card do cliente
                        if qtd_audiencias > 0:
                            with st.expander(f"👤 **{cliente}** | 📅 {qtd_audiencias} | 🗓️ próxima: {proxima}"):
                                cols = st.columns(1, gap="small")

                                for idx, (_, aud) in enumerate(audiencias_cliente.iterrows()):
                                    with st.container(border=True):
                                        col1, col2 = st.columns([1, 1])

                                        with col1:
                                            st.markdown(f"**📌 Processo:** `{aud['processo']}`")
                                            st.markdown(f"**⚖️ Réu:** {aud['reu']}")

                                        with col2:
                                            st.markdown(f"**📅 Data:** {aud['data_audiencia'].strftime('%d/%m/%Y')}")
                                            st.markdown(f"**🕐 Horário:** {aud['hora_inicio']} - {aud['hora_termino']}")

                                        # Status badge
                                        status_colors = {"Agendada": "#3498db", "Realizada": "#2ecc71", "Cancelada": "#e74c3c"}
                                        status_color = status_colors.get(aud["status"], "#95a5a6")
                                        st.markdown(f"<div style='background-color: {status_color}; padding: 4px 8px; border-radius: 3px; text-align: center; font-size: 11px; font-weight: bold; color: white;'>{aud['status']}</div>", unsafe_allow_html=True)

    # ===== SEÇÃO PERÍCIAS =====
    st.divider()

    # Filtrar perícias em aberto (não concluídas e não canceladas)
    if df_pericias.empty:
        pericias_ativas = df_pericias
    else:
        pericias_ativas = df_pericias[
            (df_pericias["status"] != "Concluída") &
            (df_pericias["status"] != "Cancelada")
        ].sort_values("data_prazo")

    with st.expander(f"🔬 **PERÍCIAS** · {len(pericias_ativas)} em aberto", expanded=False):
        if df_pericias.empty or pericias_ativas.empty:
            st.info("📋 Nenhuma perícia cadastrada no momento.")
            st.caption("ℹ️ As perícias serão listadas aqui quando cadastradas no sistema.")
        else:
            # Agrupar perícias por cliente
            clientes_com_pericias = []
            for cliente in pericias_ativas["cliente"].dropna().unique():
                pericias_cliente = pericias_ativas[pericias_ativas["cliente"] == cliente]
                data_proxima_prazo = pericias_cliente["data_prazo"].min()
                clientes_com_pericias.append((cliente, data_proxima_prazo, pericias_cliente))

            clientes_com_pericias.sort(key=lambda x: x[1])

            for cliente, _, pericias_cliente in clientes_com_pericias:
                qtd_pericias = len(pericias_cliente)
                proxima_prazo = pericias_cliente.iloc[0]["data_prazo"].strftime("%d/%m") if pd.notna(pericias_cliente.iloc[0]["data_prazo"]) else "—"

                if qtd_pericias > 0:
                    with st.expander(f"👤 **{cliente}** | 🔬 {qtd_pericias} | 📅 próximo prazo: {proxima_prazo}"):
                        for _, pericia in pericias_cliente.iterrows():
                            with st.container(border=True):
                                col1, col2 = st.columns([2, 1])

                                with col1:
                                    st.markdown(f"**📌 Processo:** `{pericia['processo']}`")
                                    st.markdown(f"**🔬 Tipo:** {pericia['tipo_pericia']}")
                                    if pericia['descricao_laudo']:
                                        st.markdown(f"**📋 Descrição:** {pericia['descricao_laudo'][:100]}...")

                                with col2:
                                    st.markdown(f"**📅 Prazo:** {pericia['data_prazo'].strftime('%d/%m/%Y') if pd.notna(pericia['data_prazo']) else '—'}")
                                    if pericia['perito_responsavel']:
                                        st.markdown(f"**👤 Perito:** {pericia['perito_responsavel']}")

                                # Status badge
                                status_colors = {"Requisitada": "#3498db", "Em andamento": "#f39c12", "Concluída": "#2ecc71", "Cancelada": "#e74c3c", "Adiada": "#9b59b6"}
                                status_color = status_colors.get(pericia["status"], "#95a5a6")
                                st.markdown(f"<div style='background-color: {status_color}; padding: 4px 8px; border-radius: 3px; text-align: center; font-size: 11px; font-weight: bold; color: white;'>{pericia['status']}</div>", unsafe_allow_html=True)

@st.dialog("📋 Ficha Integral do Cliente", width="large")
def modal_ficha_cliente(cliente: str, df_prazos: pd.DataFrame, df_processos: pd.DataFrame, df_audiencias: pd.DataFrame) -> None:
    """
    PASSO 3: Modal com Ficha Integral do Cliente (3 abas)
    Aba 1: Resumo e Status
    Aba 2: Prazos Detalhados com Ações
    Aba 3: Audiências e Timeline
    """
    if not cliente or cliente.strip() == "":
        st.error("Cliente não fornecido")
        return

    # Filtrar dados do cliente
    prazos_cliente = df_prazos[df_prazos["cliente"] == cliente].copy()
    processos_cliente = df_processos[df_processos["cliente"] == cliente].copy()
    audiencias_cliente = df_audiencias[df_audiencias["autor"] == cliente].copy()

    # Enriquecer prazos
    if not prazos_cliente.empty:
        prazos_cliente = enriquecer(prazos_cliente)

    tab1, tab2, tab3 = st.tabs(["📊 Resumo", "📋 Prazos", "📅 Audiências"])

    # ===== ABA 1: RESUMO E STATUS =====
    with tab1:
        st.markdown(f"## 👤 {cliente}")

        col1, col2, col3, col4 = st.columns(4)

        prazos_abertos = prazos_cliente[~prazos_cliente["concluido"] & ~prazos_cliente["arquivado"]]
        prazos_concluidos = prazos_cliente[prazos_cliente["concluido"]]
        prazos_vencidos = prazos_abertos[prazos_abertos["faixa"] == "Vencido"]

        col1.metric("📋 Prazos Ativos", len(prazos_abertos))
        col2.metric("✅ Concluídos", len(prazos_concluidos))
        col3.metric("🔴 Vencidos", len(prazos_vencidos))
        col4.metric("⚖️ Processos", len(processos_cliente))

        st.divider()

        if not processos_cliente.empty:
            st.markdown("### 📝 Processos do Cliente")

            for _, proc in processos_cliente.iterrows():
                with st.container(border=True):
                    col1, col2, col3 = st.columns([2, 2, 1])

                    with col1:
                        st.markdown(f"**{proc['numero']}**")
                        st.caption(f"⚔️ {proc['parte_contraria']}")

                    with col2:
                        if proc['descricao']:
                            st.caption(f"📌 {proc['descricao']}")
                        else:
                            st.caption("—")

                    with col3:
                        prazos_proc = prazos_cliente[prazos_cliente["processo"] == proc["numero"]]
                        st.metric("Prazos", len(prazos_proc[~prazos_proc["concluido"] & ~prazos_proc["arquivado"]]), label_visibility="collapsed")
        else:
            st.info("Nenhum processo cadastrado para este cliente")

    # ===== ABA 2: PRAZOS DETALHADOS COM AÇÕES =====
    with tab2:
        st.markdown("### 📋 Prazos Detalhados")

        if prazos_abertos.empty and prazos_concluidos.empty:
            st.info("Nenhum prazo cadastrado para este cliente")
        else:
            # Separar abertos e concluídos
            if not prazos_abertos.empty:
                st.markdown("#### 📌 Prazos Pendentes")

                for _, prazo in prazos_abertos.iterrows():
                    cor_fundo, emoji_status, texto_urgencia = _definir_cor_prazo(prazo)

                    # ===== BUSCAR PARTE CONTRÁRIA =====
                    parte_contraria = ""
                    if df_processos is not None and not df_processos.empty and prazo.get('processo'):
                        proc = df_processos[df_processos['numero'] == prazo['processo']]
                        if not proc.empty:
                            parte_contraria = proc.iloc[0]['parte_contraria']

                    with st.container(border=True):
                        col1, col2 = st.columns([4, 1])

                        with col1:
                            st.markdown(f"{emoji_status} **{prazo['titulo']}**")

                            col_info1, col_info2 = st.columns(2)
                            with col_info1:
                                st.caption(f"📌 Processo: `{prazo['processo']}`")
                                st.caption(f"👤 Responsável: {prazo['responsavel']}")
                                if parte_contraria:
                                    st.caption(f"⚔️ Parte Contrária: {parte_contraria[:40]}")

                            with col_info2:
                                st.caption(f"📅 Data Fatal: {prazo['data_fatal'].strftime('%d/%m/%Y')}")
                                st.caption(f"⏱️ Dias Úteis: {prazo['dias_uteis']}")

                            if prazo['descricao']:
                                st.info(f"📝 {prazo['descricao']}", icon="📝")

                        with col2:
                            st.markdown(f"<div style='background-color: {cor_fundo}; padding: 8px; border-radius: 4px; text-align: center; font-size: 12px; font-weight: bold; color: white; margin-top: 10px;'>{texto_urgencia}</div>", unsafe_allow_html=True)

                            # Botão de editar - usa session state para evitar conflito de layout
                            if st.button("✏️ Editar", key=f"editar_ficha_{prazo['id']}", use_container_width=True):
                                st.session_state.editar_prazo_id = int(prazo["id"])
                                st.session_state.modal_aberto = False
                                st.rerun()

                st.divider()

            # Concluídos
            if not prazos_concluidos.empty:
                st.markdown("#### ✅ Prazos Concluídos")

                for _, prazo in prazos_concluidos.iterrows():
                    # ===== BUSCAR PARTE CONTRÁRIA =====
                    parte_contraria = ""
                    if df_processos is not None and not df_processos.empty and prazo.get('processo'):
                        proc = df_processos[df_processos['numero'] == prazo['processo']]
                        if not proc.empty:
                            parte_contraria = proc.iloc[0]['parte_contraria']

                    with st.container(border=True):
                        col1, col2 = st.columns([4, 1])

                        with col1:
                            st.markdown(f"✅ **{prazo['titulo']}**")

                            col_info1, col_info2 = st.columns(2)
                            with col_info1:
                                st.caption(f"📌 Processo: `{prazo['processo']}`")
                                st.caption(f"👤 Responsável: {prazo['responsavel']}")
                                if parte_contraria:
                                    st.caption(f"⚔️ Parte Contrária: {parte_contraria[:40]}")

                            with col_info2:
                                try:
                                    if pd.notna(prazo['concluido_em']):
                                        data_conc = pd.Timestamp(prazo['concluido_em']).strftime('%d/%m/%Y')
                                    else:
                                        data_conc = "—"
                                except:
                                    data_conc = "—"
                                st.caption(f"✅ Concluído em: {data_conc}")
                                st.caption(f"📅 Data Fatal: {prazo['data_fatal'].strftime('%d/%m/%Y')}")

                        with col2:
                            st.markdown("<div style='background-color: #2ecc71; padding: 8px; border-radius: 4px; text-align: center; font-size: 12px; font-weight: bold; color: white; margin-top: 10px;'>✅ OK</div>", unsafe_allow_html=True)

    # ===== ABA 3: AUDIÊNCIAS E TIMELINE =====
    with tab3:
        st.markdown("### 📅 Audiências")

        if audiencias_cliente.empty:
            st.info("Nenhuma audiência cadastrada para este cliente")
        else:
            for _, aud in audiencias_cliente.iterrows():
                status_colors = {"Agendada": "#3498db", "Realizada": "#2ecc71", "Cancelada": "#e74c3c"}
                status_color = status_colors.get(aud["status"], "#95a5a6")

                with st.container(border=True):
                    col1, col2 = st.columns([3, 1])

                    with col1:
                        st.markdown(f"**📌 Processo:** `{aud['processo']}`")

                        col_info1, col_info2 = st.columns(2)
                        with col_info1:
                            st.caption(f"⚖️ Réu: {aud['reu']}")
                            st.caption(f"📍 Sala: {aud['sala']}")

                        with col_info2:
                            st.caption(f"📅 Data: {aud['data_audiencia'].strftime('%d/%m/%Y')}")
                            st.caption(f"🕐 Horário: {aud['hora_inicio']} às {aud['hora_termino']}")

                        st.caption(f"📋 Tipo: {aud['tipo']} | Formato: {aud['formato']}")

                        if aud['observacoes']:
                            st.info(f"📝 {aud['observacoes']}")

                    with col2:
                        st.markdown(f"<div style='background-color: {status_color}; padding: 8px; border-radius: 4px; text-align: center; font-size: 12px; font-weight: bold; color: white; margin-top: 10px;'>{aud['status']}</div>", unsafe_allow_html=True)

def formatar_data_brasil(data) -> str:
    """Formata data para DD/MM/YYYY de forma robusta"""
    try:
        if pd.isna(data):
            return ""
        # Se já é string, tenta converter
        if isinstance(data, str):
            ts = pd.to_datetime(data)
        else:
            ts = pd.Timestamp(data)
        return ts.strftime("%d/%m/%Y")
    except:
        return str(data)

def relatorio_prazos_ativos(df_prazos: pd.DataFrame, df_processos: pd.DataFrame) -> None:
    """
    Relatório de Prazos Ativos/Pendentes com Filtros e Export
    """
    st.markdown("### 📋 Prazos Ativos")
    st.caption("Prazos pendentes a fazer")

    if df_prazos.empty:
        st.info("Nenhum prazo cadastrado.")
        return

    # Filtrar apenas ativos (não concluído e não arquivado)
    prazos_ativos = df_prazos[(~df_prazos["concluido"]) & (~df_prazos["arquivado"])].copy()

    if prazos_ativos.empty:
        st.error("⚠️ Nenhum prazo ativo encontrado. Verifique se todos foram marcados como concluídos ou arquivados.")
        # DEBUG: Mostrar estatísticas
        col1, col2, col3 = st.columns(3)
        col1.metric("📊 Total de Prazos", len(df_prazos))
        col2.metric("✅ Concluídos", len(df_prazos[df_prazos["concluido"]]))
        col3.metric("📦 Arquivados", len(df_prazos[df_prazos["arquivado"]]))
        return

    st.divider()

    # ===== FILTROS =====
    col1, col2, col3 = st.columns(3)

    with col1:
        data_inicio = st.date_input(
            "📅 Data Início",
            value=pd.Timestamp.now(tz="America/Sao_Paulo").date() - pd.Timedelta(days=365),
            key="rel_ativos_data_inicio",
            help="Deixe em branco para ignorar"
        )

    with col2:
        data_fim = st.date_input(
            "📅 Data Fim",
            value=pd.Timestamp.now(tz="America/Sao_Paulo").date() + pd.Timedelta(days=180),
            key="rel_ativos_data_fim",
            help="Deixe em branco para ignorar"
        )

    with col3:
        responsaveis_unicos = ["Todos"] + sorted(df_prazos["responsavel"].dropna().unique().tolist())
        filtro_responsavel = st.selectbox(
            "👤 Responsável",
            responsaveis_unicos,
            key="rel_ativos_responsavel"
        )

    col4, col5 = st.columns(2)

    with col4:
        clientes_unicos = ["Todos"] + sorted(df_prazos["cliente"].dropna().unique().tolist())
        filtro_cliente = st.selectbox(
            "👤 Cliente",
            clientes_unicos,
            key="rel_ativos_cliente"
        )

    with col5:
        urgencias = ["Todos", "🔴 Vencido", "🟠 Vence hoje", "🟡 Até 3 dias", "🔵 Até 7 dias", "🟢 Mais de 7 dias"]
        filtro_urgencia = st.selectbox(
            "⚡ Urgência",
            urgencias,
            key="rel_ativos_urgencia"
        )

    st.divider()

    # ===== APLICAR FILTROS =====
    df_filtrado = prazos_ativos.copy()

    # Filtro de data
    if pd.notna(data_inicio):
        df_filtrado = df_filtrado[pd.to_datetime(df_filtrado["data_fatal"]).dt.date >= data_inicio]
    if pd.notna(data_fim):
        df_filtrado = df_filtrado[pd.to_datetime(df_filtrado["data_fatal"]).dt.date <= data_fim]

    # Filtro de responsável
    if filtro_responsavel != "Todos":
        df_filtrado = df_filtrado[df_filtrado["responsavel"] == filtro_responsavel]

    # Filtro de cliente
    if filtro_cliente != "Todos":
        df_filtrado = df_filtrado[df_filtrado["cliente"] == filtro_cliente]

    # Filtro de urgência (requer enriquecer dados)
    if filtro_urgencia != "Todos":
        df_filtrado_enriquecido = enriquecer(df_filtrado)
        faixas_mapeadas = {v: k for k, v in FAIXAS.items() if k != "Concluído"}
        chave_faixa = [k for k, v in FAIXAS.items() if v == filtro_urgencia][0] if filtro_urgencia in FAIXAS.values() else None
        if chave_faixa:
            df_filtrado = df_filtrado_enriquecido[df_filtrado_enriquecido["faixa"] == chave_faixa]

    # ===== MÉTRICAS =====
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("📋 Total Ativos", len(df_filtrado))
    col2.metric("📅 Período", f"{data_inicio.strftime('%d/%m')} a {data_fim.strftime('%d/%m')}")
    col3.metric("👤 Responsável", filtro_responsavel if filtro_responsavel != "Todos" else "Todos")
    col4.metric("🏢 Cliente", filtro_cliente if filtro_cliente != "Todos" else "Todos")

    st.divider()

    if df_filtrado.empty:
        st.info("Nenhum prazo encontrado com os filtros aplicados.")
        return

    # ===== TABELA DE RESULTADOS =====
    st.markdown("### 📋 Prazos Listados")

    # Preparar dados para exibição
    df_exibicao = df_filtrado[[
        "titulo", "cliente", "processo", "responsavel",
        "data_fatal", "descricao", "prioridade"
    ]].copy()

    # Formatar datas
    df_exibicao["data_fatal"] = df_exibicao["data_fatal"].apply(formatar_data_brasil)

    # Calcular dias faltando
    dias_faltando = []
    for _, row in df_filtrado.iterrows():
        try:
            data_fatal = pd.to_datetime(row["data_fatal"]).date()
            hoje_date = pd.Timestamp.now(tz="America/Sao_Paulo").date()
            dias = (data_fatal - hoje_date).days
            dias_faltando.append(dias)
        except:
            dias_faltando.append(None)

    df_exibicao["Dias Faltam"] = dias_faltando

    # Renomear colunas para exibição
    df_exibicao = df_exibicao.rename(columns={
        "titulo": "Prazo",
        "cliente": "Cliente",
        "processo": "Processo",
        "responsavel": "Responsável",
        "data_fatal": "Data Fatal",
        "descricao": "Descrição",
        "prioridade": "Prioridade"
    })

    # Exibir tabela com botões para abrir prazo
    st.caption("👉 Clique no botão 🔍 para abrir o prazo, consultar e editar.")

    # Criar colunas para exibição com botões - Ordem: Cliente, Papel, Processo, Prazo, Data Fatal, Responsável, Ação
    col_cliente, col_papel, col_processo, col_prazo, col_data, col_resp, col_acao = st.columns([2, 1.5, 1.8, 1.8, 1.8, 1.5, 0.6])

    with col_cliente:
        st.markdown("**Cliente**")
    with col_papel:
        st.markdown("**Papel**")
    with col_processo:
        st.markdown("**Processo**")
    with col_prazo:
        st.markdown("**Prazo**")
    with col_data:
        st.markdown("**Data Fatal**")
    with col_resp:
        st.markdown("**Responsável**")
    with col_acao:
        st.markdown("**Ação**")

    st.divider()

    # Exibir cada linha com botão
    for idx, (_, row) in enumerate(df_filtrado.iterrows()):
        col_cliente, col_papel, col_processo, col_prazo, col_data, col_resp, col_acao = st.columns([2, 1.5, 1.8, 1.8, 1.8, 1.5, 0.6])

        # Buscar papel do cliente no df_processos
        papel_cliente = "—"
        if row["processo"] and not df_processos.empty:
            proc_match = df_processos[df_processos["numero"] == row["processo"]]
            if not proc_match.empty:
                papel_cli = proc_match.iloc[0].get("papel_cliente", "")
                papel_cliente = papel_cli if papel_cli and pd.notna(papel_cli) else "—"

        with col_cliente:
            st.caption(row["cliente"])
        with col_papel:
            st.caption(f"📋 {papel_cliente}")
        with col_processo:
            st.caption(str(row["processo"]) if row["processo"] else "—")
        with col_prazo:
            st.caption(row["titulo"])
        with col_data:
            st.caption(formatar_data_brasil(row["data_fatal"]))
        with col_resp:
            st.caption(row["responsavel"])
        with col_acao:
            if st.button("🔍", key=f"btn_ver_prazo_{row['id']}", help="Abrir prazo", use_container_width=True):
                st.session_state.abrir_prazo_id = int(row["id"])
                st.rerun()

    st.divider()

    # ===== EXPORT EM EXCEL =====
    st.markdown("### 📥 Exportar Pauta")

    excel_path = gerar_excel_bonito(df_filtrado, df_processos)

    if excel_path:
        with open(excel_path, "rb") as f:
            st.download_button(
                label="📊 Baixar Pauta em Excel",
                data=f.read(),
                file_name=f"pauta_ativos_{data_inicio.strftime('%d_%m_%Y')}_a_{data_fim.strftime('%d_%m_%Y')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )

def relatorio_prazos_concluidos(df_prazos: pd.DataFrame, df_processos: pd.DataFrame) -> None:
    """
    PASSO 2.5: Relatório de Prazos Concluídos com Filtros e Export
    """
    st.markdown("### ✅ Prazos Concluídos")
    st.caption("Histórico e análise de prazos finalizados")

    if df_prazos.empty:
        st.info("Nenhum prazo cadastrado.")
        return

    # Filtrar apenas concluídos
    prazos_concluidos = df_prazos[df_prazos["concluido"] == True].copy()

    if prazos_concluidos.empty:
        st.warning("Nenhum prazo concluído ainda.")
        return

    st.divider()

    # ===== BUSCA RÁPIDA POR CLIENTE =====
    col_busca, col_vazio = st.columns([3, 2])

    with col_busca:
        busca_cliente = st.text_input("🔍 Buscar Cliente:", key="busca_concluidos", placeholder="Digite o nome do cliente...")

        if busca_cliente.strip():
            # Filtrar clientes que correspondem à busca
            clientes_filtrados = sorted([
                c for c in prazos_concluidos["cliente"].dropna().unique()
                if busca_cliente.lower() in c.lower()
            ])

            if clientes_filtrados:
                cliente_selecionado = st.selectbox(
                    "Selecione:",
                    clientes_filtrados,
                    key="cliente_sel_concluidos"
                )
            else:
                st.warning("Nenhum cliente encontrado com esse nome.")
                cliente_selecionado = None
        else:
            cliente_selecionado = None

    # ===== RESUMO DO CLIENTE SELECIONADO =====
    if cliente_selecionado:
        prazos_cliente = prazos_concluidos[prazos_concluidos["cliente"] == cliente_selecionado]

        col1, col2, col3 = st.columns(3)
        col1.metric("✅ Prazos Concluídos", len(prazos_cliente))
        col2.metric("📋 Responsáveis", prazos_cliente["responsavel"].nunique())

        # Calcular período com segurança
        try:
            datas_validas = pd.to_datetime(prazos_cliente["concluido_em"]).dropna()
            if len(datas_validas) > 0:
                data_min = datas_validas.min().strftime('%d/%m')
                data_max = datas_validas.max().strftime('%d/%m')
                periodo = f"{data_min} a {data_max}"
            else:
                periodo = "—"
        except:
            periodo = "—"

        col3.metric("📅 Período", periodo)

        st.divider()

    # ===== FILTROS =====
    col1, col2, col3 = st.columns(3)

    with col1:
        data_inicio = st.date_input(
            "📅 Data Início",
            value=pd.Timestamp.now(tz="America/Sao_Paulo").date() - pd.Timedelta(days=30),
            key="rel_data_inicio"
        )

    with col2:
        data_fim = st.date_input(
            "📅 Data Fim",
            value=pd.Timestamp.now(tz="America/Sao_Paulo").date(),
            key="rel_data_fim"
        )

    with col3:
        responsaveis_unicos = ["Todos"] + sorted(df_prazos["responsavel"].dropna().unique().tolist())
        filtro_responsavel = st.selectbox(
            "👤 Responsável",
            responsaveis_unicos,
            key="rel_responsavel"
        )

    st.divider()

    # ===== APLICAR FILTROS =====
    df_filtrado = prazos_concluidos.copy()

    # Filtro GLOBAL de cliente (vem da busca no topo)
    # Se cliente foi selecionado na busca, filtrar APENAS ele
    if cliente_selecionado:
        df_filtrado = df_filtrado[df_filtrado["cliente"] == cliente_selecionado]

    # Filtro de data
    # First, remove records without conclusion date
    df_filtrado = df_filtrado[df_filtrado["concluido_em"].notna()]

    if pd.notna(data_inicio):
        df_filtrado = df_filtrado[pd.to_datetime(df_filtrado["concluido_em"], errors='coerce').dt.date >= data_inicio]
    if pd.notna(data_fim):
        df_filtrado = df_filtrado[pd.to_datetime(df_filtrado["concluido_em"], errors='coerce').dt.date <= data_fim]

    # Filtro de responsável
    if filtro_responsavel != "Todos":
        df_filtrado = df_filtrado[df_filtrado["responsavel"] == filtro_responsavel]

    # ===== MÉTRICAS =====
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("✅ Total Concluídos", len(df_filtrado))
    col2.metric("📅 Período", f"{data_inicio.strftime('%d/%m')} a {data_fim.strftime('%d/%m')}")
    col3.metric("👤 Responsável", filtro_responsavel if filtro_responsavel != "Todos" else "Todos")
    col4.metric("🏢 Cliente", cliente_selecionado if cliente_selecionado else "Todos")

    st.divider()

    if df_filtrado.empty:
        st.info("Nenhum prazo encontrado com os filtros aplicados.")
        return

    # ===== TABELA DE RESULTADOS =====
    st.markdown("### 📋 Prazos Concluídos")
    st.caption("👉 Clique no botão 🔍 para ver detalhes e observações do prazo concluído.")

    # Criar colunas para exibição com botões - Ordem: Cliente, Papel, Processo, Prazo, Data Fatal, Responsável, Ação
    col_cliente, col_papel, col_processo, col_prazo, col_data_fatal, col_data_conc, col_resp, col_acao = st.columns([1.8, 1.3, 1.5, 1.5, 1.3, 1.3, 1.3, 0.6])

    with col_cliente:
        st.markdown("**Cliente**")
    with col_papel:
        st.markdown("**Papel**")
    with col_processo:
        st.markdown("**Processo**")
    with col_prazo:
        st.markdown("**Prazo**")
    with col_data_fatal:
        st.markdown("**Data Fatal**")
    with col_data_conc:
        st.markdown("**Concluído**")
    with col_resp:
        st.markdown("**Responsável**")
    with col_acao:
        st.markdown("**Ação**")

    st.divider()

    # Exibir cada linha com botão
    for idx, (_, prazo) in enumerate(df_filtrado.iterrows()):
        col_cliente, col_papel, col_processo, col_prazo, col_data_fatal, col_data_conc, col_resp, col_acao = st.columns([1.8, 1.3, 1.5, 1.5, 1.3, 1.3, 1.3, 0.6])

        # Buscar papel do cliente no df_processos
        papel_cliente = "—"
        if prazo["processo"] and not df_processos.empty:
            proc_match = df_processos[df_processos["numero"] == prazo["processo"]]
            if not proc_match.empty:
                papel_cli = proc_match.iloc[0].get("papel_cliente", "")
                papel_cliente = papel_cli if papel_cli and pd.notna(papel_cli) else "—"

        with col_cliente:
            st.caption(prazo["cliente"])
        with col_papel:
            st.caption(f"📋 {papel_cliente}")
        with col_processo:
            st.caption(str(prazo["processo"]) if prazo["processo"] else "—")
        with col_prazo:
            st.caption(prazo["titulo"])
        with col_data_fatal:
            st.caption(formatar_data_brasil(prazo["data_fatal"]))
        with col_data_conc:
            st.caption(formatar_data_brasil(prazo["concluido_em"]))
        with col_resp:
            st.caption(prazo["responsavel"])
        with col_acao:
            if st.button("🔍", key=f"btn_ver_concluido_{prazo['id']}", help="Ver detalhes", use_container_width=True):
                st.session_state.abrir_prazo_id = int(prazo["id"])
                st.rerun()

    st.divider()

    # ===== EXPORT EM EXCEL =====
    st.markdown("### 📥 Exportar Relatório")

    excel_path = gerar_excel_bonito(df_filtrado, df_processos)

    if excel_path:
        with open(excel_path, "rb") as f:
            st.download_button(
                label="📊 Baixar em Excel",
                data=f.read(),
                file_name=f"relatorio_concluidos_{data_inicio.strftime('%d_%m_%Y')}_a_{data_fim.strftime('%d_%m_%Y')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )

    st.divider()

    # ===== AÇÕES EM LOTE =====
    st.markdown("### 🗑️ Arquivar Prazos Concluídos")
    st.info("Arquive os prazos concluídos para manter a interface limpa. Você pode restaurá-los depois na aba 'Pauta'.")

    if st.button("📦 Arquivar Todos Filtrados", use_container_width=True, type="secondary"):
        ids_para_arquivar = df_filtrado["id"].tolist()
        if ids_para_arquivar:
            campos_atualizacao = {id_prazo: {"arquivado": True} for id_prazo in ids_para_arquivar}
            atualizar_campos(campos_atualizacao)
            st.session_state.aviso = f"✅ {len(ids_para_arquivar)} prazo(s) arquivado(s)!"
            st.rerun()

def relatorio_audiencias(df_audiencias: pd.DataFrame) -> None:
    """
    Relatório de Audiências com Filtros e Export
    """
    st.markdown("### 📅 Audiências")
    st.caption("Acompanhe audiências programadas e realizadas")

    if df_audiencias.empty:
        st.info("Nenhuma audiência cadastrada.")
        return

    st.divider()

    # ===== FILTROS =====
    col1, col2, col3 = st.columns(3)

    with col1:
        data_inicio = st.date_input(
            "📅 Data Início",
            value=pd.Timestamp.now(tz="America/Sao_Paulo").date(),
            key="rel_aud_data_inicio"
        )

    with col2:
        data_fim = st.date_input(
            "📅 Data Fim",
            value=pd.Timestamp.now(tz="America/Sao_Paulo").date() + pd.Timedelta(days=90),
            key="rel_aud_data_fim"
        )

    with col3:
        statuses = ["Todos"] + sorted(df_audiencias["status"].dropna().unique().tolist())
        filtro_status = st.selectbox(
            "🎯 Status",
            statuses,
            key="rel_aud_status"
        )

    col4, col5 = st.columns(2)

    with col4:
        formatos = ["Todos"] + sorted(df_audiencias["formato"].dropna().unique().tolist())
        filtro_formato = st.selectbox(
            "💻 Formato",
            formatos,
            key="rel_aud_formato"
        )

    with col5:
        tipos = ["Todos"] + sorted(df_audiencias["tipo"].dropna().unique().tolist())
        filtro_tipo = st.selectbox(
            "📋 Tipo",
            tipos,
            key="rel_aud_tipo"
        )

    st.divider()

    # ===== APLICAR FILTROS =====
    df_filtrado = df_audiencias.copy()

    # Filtro de data
    if pd.notna(data_inicio):
        df_filtrado = df_filtrado[pd.to_datetime(df_filtrado["data_audiencia"]).dt.date >= data_inicio]
    if pd.notna(data_fim):
        df_filtrado = df_filtrado[pd.to_datetime(df_filtrado["data_audiencia"]).dt.date <= data_fim]

    # Filtro de status
    if filtro_status != "Todos":
        df_filtrado = df_filtrado[df_filtrado["status"] == filtro_status]

    # Filtro de formato
    if filtro_formato != "Todos":
        df_filtrado = df_filtrado[df_filtrado["formato"] == filtro_formato]

    # Filtro de tipo
    if filtro_tipo != "Todos":
        df_filtrado = df_filtrado[df_filtrado["tipo"] == filtro_tipo]

    # ===== MÉTRICAS =====
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("📅 Total", len(df_filtrado))
    col2.metric("📅 Período", f"{data_inicio.strftime('%d/%m')} a {data_fim.strftime('%d/%m')}")
    col3.metric("🎯 Status", filtro_status if filtro_status != "Todos" else "Todos")
    col4.metric("💻 Formato", filtro_formato if filtro_formato != "Todos" else "Todos")

    st.divider()

    if df_filtrado.empty:
        st.info("Nenhuma audiência encontrada com os filtros aplicados.")
        return

    # ===== TABELA DE RESULTADOS =====
    st.markdown("### 📋 Audiências Listadas")

    # Preparar dados para exibição
    df_exibicao = df_filtrado[[
        "processo", "autor", "reu", "data_audiencia", "hora_inicio",
        "hora_termino", "sala", "tipo", "formato", "status"
    ]].copy()

    # Formatar datas de audiência
    df_exibicao["data_audiencia"] = df_exibicao["data_audiencia"].apply(formatar_data_brasil)

    # Renomear colunas
    df_exibicao = df_exibicao.rename(columns={
        "processo": "Processo",
        "autor": "Autor",
        "reu": "Réu",
        "data_audiencia": "Data",
        "hora_inicio": "Início",
        "hora_termino": "Término",
        "sala": "Sala",
        "tipo": "Tipo",
        "formato": "Formato",
        "status": "Status"
    })

    # Exibir tabela
    st.dataframe(
        df_exibicao,
        use_container_width=True,
        height=400,
        hide_index=True
    )

    # Excel com o nome do relatório e o período escolhido
    ini_txt = data_inicio.strftime("%d/%m/%Y") if data_inicio else "—"
    fim_txt = data_fim.strftime("%d/%m/%Y") if data_fim else "—"
    titulo_xls = f"Audiências — período de {ini_txt} a {fim_txt} — status: {filtro_status}"
    caminho_xls = gerar_excel_processos_fase(df_exibicao.fillna(""), titulo_xls, nome_aba="Audiências")
    with open(caminho_xls, "rb") as arq:
        st.download_button(
            "📊 Baixar Excel",
            data=arq.read(),
            file_name=f"audiencias_{dt.date.today().strftime('%d_%m_%Y')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key="baixar_relatorio_audiencias",
        )

def gerar_relatorio_cliente_excel(df_prazos: pd.DataFrame, df_processos: pd.DataFrame, cliente: str, fase: str, status: str = "Todos"):
    """Gera Excel com o relatório de cliente e fase"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    import tempfile

    if df_prazos.empty:
        return None

    # Filtrar dados do cliente
    prazos_cliente = df_prazos[df_prazos["cliente"] == cliente].copy()

    if not prazos_cliente.empty:
        processos_cliente = df_processos[df_processos["cliente"] == cliente]
        if fase != "Todas as Fases":
            processos_cliente = processos_cliente[processos_cliente["fase"] == fase]

        numeros_processos = processos_cliente["numero"].tolist()
        prazos_cliente = prazos_cliente[prazos_cliente["processo"].isin(numeros_processos)]

    # Filtro de status (abertos / concluídos), igual ao que está na tela
    if status == "Apenas Abertos":
        prazos_cliente = prazos_cliente[(~prazos_cliente["concluido"]) & (~prazos_cliente["arquivado"])]
    elif status == "Apenas Concluídos":
        prazos_cliente = prazos_cliente[prazos_cliente["concluido"]]

    if prazos_cliente.empty:
        return None

    # Preparar dados para export
    df_export = prazos_cliente[["titulo", "processo", "data_fatal", "responsavel", "prioridade", "concluido", "concluido_em"]].copy()

    # Adicionar informações do processo (parte adversária)
    df_processos_info = df_processos[["numero", "parte_contraria"]].drop_duplicates(subset=["numero"])
    df_export = df_export.merge(df_processos_info, left_on="processo", right_on="numero", how="left")
    df_export["parte_contraria"] = df_export["parte_contraria"].fillna("—")
    df_export = df_export.drop(columns=["numero"])

    df_export = df_export.rename(columns={
        "titulo": "Prazo",
        "processo": "Nº Processo",
        "parte_contraria": "Parte Adversária",
        "data_fatal": "Data Fatal",
        "responsavel": "Responsável",
        "prioridade": "Prioridade",
        "concluido": "Status",
        "concluido_em": "Data Conclusão"
    })

    # Formatar datas
    try:
        df_export["Data Fatal"] = pd.to_datetime(df_export["Data Fatal"]).dt.strftime("%d/%m/%Y")
    except:
        df_export["Data Fatal"] = df_export["Data Fatal"].astype(str)

    # Formatar Data Conclusão com tratamento robusto
    df_export["Data Conclusão"] = df_export["Data Conclusão"].astype(str).replace("None", "").replace("NaT", "").str.strip()

    def formatar_data_conclusao(data_str):
        if not data_str or data_str in ["None", "NaT", "nan", ""]:
            return "—"
        try:
            data = pd.Timestamp(data_str)
            if pd.isna(data):
                return "—"
            return data.strftime("%d/%m/%Y")
        except:
            return "—"

    df_export["Data Conclusão"] = df_export["Data Conclusão"].apply(formatar_data_conclusao)

    # Formatar status
    df_export["Status"] = df_export["Status"].apply(lambda x: "✅ Concluído" if x else "🔴 Em Aberto")

    # Reordenar colunas conforme solicitado
    df_export = df_export[["Parte Adversária", "Nº Processo", "Prazo", "Data Fatal", "Responsável", "Prioridade", "Status", "Data Conclusão"]]

    # Criar workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Relatório"

    # Estilos
    header_fill = PatternFill(start_color="1f4788", end_color="1f4788", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=12)
    title_font = Font(bold=True, size=14)
    border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    center_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

    # Título
    ws.merge_cells("A1:H1")
    title_cell = ws["A1"]
    title_cell.value = f"Relatório de Prazos - {cliente}"
    title_cell.font = title_font
    title_cell.alignment = center_alignment

    # Fase
    ws.merge_cells("A2:H2")
    phase_cell = ws["A2"]
    phase_cell.value = f"Fase: {fase}"
    phase_cell.font = Font(italic=True)
    phase_cell.alignment = center_alignment

    ws.append([])  # Linha em branco

    # Cabeçalho da tabela
    colunas = ["Parte Adversária", "Nº Processo", "Prazo", "Data Fatal", "Responsável", "Prioridade", "Status", "Data Conclusão"]
    larguras = [25, 20, 30, 15, 18, 12, 18, 18]

    for col_num, (titulo, largura) in enumerate(zip(colunas, larguras), 1):
        cell = ws.cell(row=4, column=col_num)
        cell.value = titulo
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center_alignment
        cell.border = border
        ws.column_dimensions[cell.column_letter].width = largura

    # Dados
    for row_num, (_, row) in enumerate(df_export.iterrows(), 5):
        for col_num, titulo in enumerate(colunas, 1):
            cell = ws.cell(row=row_num, column=col_num)
            cell.value = row[titulo]
            cell.border = border
            # Centralizar: Nº Processo (2), Data Fatal (4), Prioridade (6), Status (7)
            cell.alignment = center_alignment if col_num in [2, 4, 6, 7] else left_alignment

    # Configuração de impressão
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "4:4"
    ws.freeze_panes = "A5"

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        wb.save(tmp.name)
        return tmp.name

def gerar_relatorio_cliente_excel_todos(df_prazos: pd.DataFrame, df_processos: pd.DataFrame, fase: str, status: str = "Todos"):
    """Gera Excel com o relatório de TODOS os clientes e uma fase específica"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    import tempfile

    if df_prazos.empty:
        return None

    # Filtrar prazos por fase se não for "Todas as Fases"
    prazos_para_export = df_prazos.copy()

    if fase != "Todas as Fases":
        processos_fase = df_processos[df_processos["fase"] == fase]
        if processos_fase.empty:
            return None
        numeros_processos = processos_fase["numero"].tolist()
        prazos_para_export = prazos_para_export[prazos_para_export["processo"].isin(numeros_processos)]

    # Filtro de status (abertos / concluídos), igual ao que está na tela
    if status == "Apenas Abertos":
        prazos_para_export = prazos_para_export[(~prazos_para_export["concluido"]) & (~prazos_para_export["arquivado"])]
    elif status == "Apenas Concluídos":
        prazos_para_export = prazos_para_export[prazos_para_export["concluido"]]


    if prazos_para_export.empty:
        return None

    # Preparar dados para export
    df_export = prazos_para_export[["titulo", "processo", "cliente", "data_fatal", "responsavel", "prioridade", "concluido", "concluido_em"]].copy()

    # Adicionar informações do processo (parte adversária)
    df_processos_info = df_processos[["numero", "parte_contraria"]].drop_duplicates(subset=["numero"])
    df_export = df_export.merge(df_processos_info, left_on="processo", right_on="numero", how="left")
    df_export["parte_contraria"] = df_export["parte_contraria"].fillna("—")
    df_export = df_export.drop(columns=["numero"])

    df_export = df_export.rename(columns={
        "titulo": "Prazo",
        "processo": "Nº Processo",
        "cliente": "Cliente",
        "parte_contraria": "Parte Adversária",
        "data_fatal": "Data Fatal",
        "responsavel": "Responsável",
        "prioridade": "Prioridade",
        "concluido": "Status",
        "concluido_em": "Data Conclusão"
    })

    # Formatar datas
    try:
        df_export["Data Fatal"] = pd.to_datetime(df_export["Data Fatal"]).dt.strftime("%d/%m/%Y")
    except:
        df_export["Data Fatal"] = df_export["Data Fatal"].astype(str)

    # Formatar Data Conclusão com tratamento robusto
    df_export["Data Conclusão"] = df_export["Data Conclusão"].astype(str).replace("None", "").replace("NaT", "").str.strip()

    def formatar_data_conclusao(data_str):
        if not data_str or data_str in ["None", "NaT", "nan", ""]:
            return "—"
        try:
            data = pd.Timestamp(data_str)
            if pd.isna(data):
                return "—"
            return data.strftime("%d/%m/%Y")
        except:
            return "—"

    df_export["Data Conclusão"] = df_export["Data Conclusão"].apply(formatar_data_conclusao)

    # Formatar status
    df_export["Status"] = df_export["Status"].apply(lambda x: "✅ Concluído" if x else "🔴 Em Aberto")

    # Reordenar colunas conforme solicitado
    df_export = df_export[["Cliente", "Parte Adversária", "Nº Processo", "Prazo", "Data Fatal", "Responsável", "Prioridade", "Status", "Data Conclusão"]]

    # Criar workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Relatório"

    # Estilos
    header_fill = PatternFill(start_color="1f4788", end_color="1f4788", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=12)
    title_font = Font(bold=True, size=14)
    border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    center_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

    # Título
    ws.merge_cells("A1:I1")
    title_cell = ws["A1"]
    title_cell.value = "Relatório de Prazos - Todos os Clientes"
    title_cell.font = title_font
    title_cell.alignment = center_alignment

    # Fase
    ws.merge_cells("A2:I2")
    phase_cell = ws["A2"]
    phase_cell.value = f"Fase: {fase}"
    phase_cell.font = Font(italic=True)
    phase_cell.alignment = center_alignment

    ws.append([])  # Linha em branco

    # Cabeçalho da tabela
    colunas = ["Cliente", "Parte Adversária", "Nº Processo", "Prazo", "Data Fatal", "Responsável", "Prioridade", "Status", "Data Conclusão"]
    larguras = [20, 25, 20, 30, 15, 18, 12, 18, 18]

    for col_num, (titulo, largura) in enumerate(zip(colunas, larguras), 1):
        cell = ws.cell(row=4, column=col_num)
        cell.value = titulo
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center_alignment
        cell.border = border
        ws.column_dimensions[cell.column_letter].width = largura

    # Dados
    for row_num, (_, row) in enumerate(df_export.iterrows(), 5):
        for col_num, titulo in enumerate(colunas, 1):
            cell = ws.cell(row=row_num, column=col_num)
            cell.value = row[titulo]
            cell.border = border
            # Centralizar: Nº Processo (3), Data Fatal (5), Prioridade (7), Status (8)
            cell.alignment = center_alignment if col_num in [3, 5, 7, 8] else left_alignment

    # Configuração de impressão
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "4:4"
    ws.freeze_panes = "A5"

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        wb.save(tmp.name)
        return tmp.name

def gerar_relatorio_cliente_pdf(df_prazos: pd.DataFrame, df_processos: pd.DataFrame, cliente: str, fase: str):
    """Gera PDF com o relatório de cliente e fase"""
    from reportlab.lib.pagesizes import landscape, A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
    import tempfile
    from datetime import datetime

    if df_prazos.empty:
        return None

    # Filtrar dados do cliente
    prazos_cliente = df_prazos[df_prazos["cliente"] == cliente].copy()

    if not prazos_cliente.empty:
        processos_cliente = df_processos[df_processos["cliente"] == cliente]
        if fase != "Todas as Fases":
            processos_cliente = processos_cliente[processos_cliente["fase"] == fase]

        numeros_processos = processos_cliente["numero"].tolist()
        prazos_cliente = prazos_cliente[prazos_cliente["processo"].isin(numeros_processos)]

    if prazos_cliente.empty:
        return None

    # Preparar dados
    prazos_cliente = enriquecer(prazos_cliente).sort_values("data_fatal")

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        pdf_path = tmp.name

    doc = SimpleDocTemplate(pdf_path, pagesize=landscape(A4), topMargin=0.5*inch, bottomMargin=0.5*inch)
    story = []

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        textColor=colors.HexColor("#1f4788"),
        spaceAfter=6,
        alignment=1  # center
    )
    subtitle_style = ParagraphStyle(
        'CustomSubtitle',
        parent=styles['Normal'],
        fontSize=11,
        textColor=colors.HexColor("#555555"),
        spaceAfter=12,
        alignment=1  # center
    )

    # Título
    story.append(Paragraph(f"Relatório de Prazos - {cliente}", title_style))
    story.append(Paragraph(f"Fase: {fase} | Gerado em {datetime.now().strftime('%d/%m/%Y às %H:%M')}", subtitle_style))
    story.append(Spacer(1, 0.3*inch))

    # Tabela de prazos em aberto
    prazos_abertos = prazos_cliente[(~prazos_cliente["concluido"]) & (~prazos_cliente["arquivado"])]

    if not prazos_abertos.empty:
        story.append(Paragraph("📋 PRAZOS EM ABERTO", ParagraphStyle(
            'SectionTitle',
            parent=styles['Heading2'],
            fontSize=12,
            textColor=colors.HexColor("#d32f2f"),
            spaceAfter=10
        )))

        dados_abertos = [["Urgência", "Prazo", "Processo", "Data Fatal", "Responsável", "Prioridade"]]
        for _, row in prazos_abertos.iterrows():
            dados_abertos.append([
                row.get("faixa", "—"),
                row["titulo"],
                str(row["processo"]) if row["processo"] else "—",
                formatar_data_brasil(row["data_fatal"]),
                row["responsavel"],
                row["prioridade"]
            ])

        table_abertos = Table(dados_abertos, colWidths=[1.5*inch, 2.2*inch, 1.8*inch, 1.5*inch, 1.5*inch, 1.2*inch])
        table_abertos.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1f4788")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f5")]),
        ]))
        story.append(table_abertos)
        story.append(Spacer(1, 0.3*inch))

    # Tabela de prazos concluídos
    prazos_concluidos = prazos_cliente[prazos_cliente["concluido"]]

    if not prazos_concluidos.empty:
        story.append(Paragraph("✅ PRAZOS CONCLUÍDOS", ParagraphStyle(
            'SectionTitle',
            parent=styles['Heading2'],
            fontSize=12,
            textColor=colors.HexColor("#388e3c"),
            spaceAfter=10
        )))

        dados_concluidos = [["Prazo", "Processo", "Data Fatal", "Concluído em", "Responsável"]]
        for _, row in prazos_concluidos.iterrows():
            data_conc = pd.to_datetime(row["concluido_em"]).strftime("%d/%m/%Y") if pd.notna(row["concluido_em"]) else "—"
            dados_concluidos.append([
                row["titulo"],
                str(row["processo"]) if row["processo"] else "—",
                formatar_data_brasil(row["data_fatal"]),
                data_conc,
                row["responsavel"]
            ])

        table_concluidos = Table(dados_concluidos, colWidths=[2.5*inch, 1.8*inch, 1.5*inch, 1.5*inch, 1.5*inch])
        table_concluidos.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1f4788")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f5")]),
        ]))
        story.append(table_concluidos)

    doc.build(story)
    return pdf_path

def gerar_relatorio_cliente_pdf_simples(df_prazos: pd.DataFrame, df_processos: pd.DataFrame, cliente: str, fase: str):
    """Gera PDF simples com o relatório de cliente e fase usando fpdf2"""
    try:
        from fpdf import FPDF
    except ImportError:
        return None

    import tempfile
    from datetime import datetime

    if df_prazos.empty:
        return None

    # Filtrar dados do cliente
    prazos_cliente = df_prazos[df_prazos["cliente"] == cliente].copy()

    if not prazos_cliente.empty:
        processos_cliente = df_processos[df_processos["cliente"] == cliente]
        if fase != "Todas as Fases":
            processos_cliente = processos_cliente[processos_cliente["fase"] == fase]

        numeros_processos = processos_cliente["numero"].tolist()
        prazos_cliente = prazos_cliente[prazos_cliente["processo"].isin(numeros_processos)]

    if prazos_cliente.empty:
        return None

    # Preparar dados
    prazos_cliente = enriquecer(prazos_cliente).sort_values("data_fatal")

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        pdf_path = tmp.name

    try:
        pdf = FPDF(orientation='L', unit='mm', format='A4')
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 16)
        pdf.set_text_color(31, 71, 136)
        pdf.cell(0, 10, f"Relatorio de Prazos - {cliente}", ln=True, align="C")

        pdf.set_font("Helvetica", "I", 10)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(0, 8, f"Fase: {fase} | Gerado em {datetime.now().strftime('%d/%m/%Y %H:%M')}", ln=True, align="C")
        pdf.ln(5)

        # Prazos em aberto
        prazos_abertos = prazos_cliente[(~prazos_cliente["concluido"]) & (~prazos_cliente["arquivado"])]

        if not prazos_abertos.empty:
            pdf.set_font("Helvetica", "B", 12)
            pdf.set_text_color(211, 47, 47)
            pdf.cell(0, 8, "PRAZOS EM ABERTO", ln=True)
            pdf.ln(2)

            pdf.set_font("Helvetica", "B", 9)
            pdf.set_text_color(255, 255, 255)
            pdf.set_fill_color(31, 71, 136)

            col_widths = [25, 50, 30, 25, 35, 20]
            headers = ["Urgencia", "Prazo", "Processo", "Data Fatal", "Responsavel", "Prioridade"]

            for header, width in zip(headers, col_widths):
                pdf.cell(width, 8, header, border=1, align="C", fill=True)
            pdf.ln()

            pdf.set_font("Helvetica", "", 8)
            pdf.set_text_color(0, 0, 0)

            for idx, (_, row) in enumerate(prazos_abertos.iterrows()):
                fill = idx % 2 == 0
                if fill:
                    pdf.set_fill_color(245, 245, 245)

                faixa = str(row.get("faixa", "—"))[:20]
                prazo = str(row["titulo"])[:20]
                processo = str(row["processo"]) if row["processo"] else "—"
                data = formatar_data_brasil(row["data_fatal"])
                resp = str(row["responsavel"])[:15]
                prior = str(row["prioridade"])

                valores = [faixa, prazo, processo, data, resp, prior]

                for valor, width in zip(valores, col_widths):
                    pdf.cell(width, 7, str(valor), border=1, align="C", fill=fill)
                pdf.ln()

            pdf.ln(3)

        # Prazos concluídos
        prazos_concluidos = prazos_cliente[prazos_cliente["concluido"]]

        if not prazos_concluidos.empty:
            pdf.set_font("Helvetica", "B", 12)
            pdf.set_text_color(56, 142, 60)
            pdf.cell(0, 8, "PRAZOS CONCLUIDOS", ln=True)
            pdf.ln(2)

            pdf.set_font("Helvetica", "B", 9)
            pdf.set_text_color(255, 255, 255)
            pdf.set_fill_color(31, 71, 136)

            col_widths = [60, 30, 25, 25, 35]
            headers = ["Prazo", "Processo", "Data Fatal", "Concluido", "Responsavel"]

            for header, width in zip(headers, col_widths):
                pdf.cell(width, 8, header, border=1, align="C", fill=True)
            pdf.ln()

            pdf.set_font("Helvetica", "", 8)
            pdf.set_text_color(0, 0, 0)

            for idx, (_, row) in enumerate(prazos_concluidos.iterrows()):
                fill = idx % 2 == 0
                if fill:
                    pdf.set_fill_color(245, 245, 245)

                prazo = str(row["titulo"])[:20]
                processo = str(row["processo"]) if row["processo"] else "—"
                data_fatal = formatar_data_brasil(row["data_fatal"])
                data_conc = pd.to_datetime(row["concluido_em"]).strftime("%d/%m/%Y") if pd.notna(row["concluido_em"]) else "—"
                resp = str(row["responsavel"])[:15]

                valores = [prazo, processo, data_fatal, data_conc, resp]

                for valor, width in zip(valores, col_widths):
                    pdf.cell(width, 7, str(valor), border=1, align="C", fill=fill)
                pdf.ln()

        pdf.output(pdf_path)
        return pdf_path

    except Exception as e:
        return None

def relatorio_cliente_fase(df_prazos: pd.DataFrame, df_processos: pd.DataFrame) -> None:
    """
    Relatório filtrado por Cliente e Fase do Processo
    Exibe: Último prazo concluído e prazos em aberto
    """
    st.markdown("### 🔍 Filtro por Cliente & Fase")
    st.caption("Visualize o último prazo concluído e todos os prazos em aberto para um cliente específico")

    if df_prazos.empty:
        st.info("Nenhum prazo cadastrado.")
        return

    if df_processos.empty:
        st.info("Nenhum processo cadastrado.")
        return

    st.divider()

    # ===== SELEÇÃO DE CLIENTE =====
    clientes_unicos = sorted(df_processos["cliente"].dropna().unique().tolist())

    if not clientes_unicos:
        st.info("Nenhum cliente cadastrado nos processos.")
        return

    clientes_com_todos = ["📌 Todos os Clientes"] + clientes_unicos

    col1, col2 = st.columns(2)

    with col1:
        cliente_selecionado = st.selectbox(
            "👤 Selecione o Cliente",
            clientes_com_todos,
            key="rel_cliente_fase_cliente",
            index=0
        )

    # ===== SELEÇÃO DE FASE (OPCIONAL) =====
    with col2:
        fases_com_todos = ["Todas as Fases"] + FASES_PROCESSO
        fase_selecionada = st.selectbox(
            "📋 Selecione a Fase",
            fases_com_todos,
            key="rel_cliente_fase_fase",
            index=0
        )

    # ===== SELEÇÃO DE STATUS (NOVO) =====
    col3, col4 = st.columns([2, 2])
    with col3:
        status_filtro = st.selectbox(
            "📊 Filtro de Status",
            ["Todos", "Apenas Abertos", "Apenas Concluídos"],
            key="rel_cliente_fase_status",
            index=0,
            help="Selecione para filtrar prazos por status"
        )

    st.divider()

    # ===== FILTRAR DADOS DO CLIENTE =====
    # Verificar se "Todos os Clientes" foi selecionado
    if cliente_selecionado == "📌 Todos os Clientes":
        # Mostrar todos os prazos (de todos os clientes)
        processos_cliente = df_processos.copy()
        prazos_cliente = df_prazos.copy()
    else:
        # Obter processos do cliente específico
        processos_cliente = df_processos[df_processos["cliente"] == cliente_selecionado]

        # Filtrar prazos do cliente específico
        prazos_cliente = df_prazos[df_prazos["cliente"] == cliente_selecionado].copy()

        if prazos_cliente.empty:
            st.warning(f"Nenhum prazo encontrado para {cliente_selecionado}.")
            return

    # Se uma fase específica foi selecionada, filtrar pelos processos daquela fase
    if fase_selecionada != "Todas as Fases":
        processos_fase = processos_cliente[processos_cliente["fase"] == fase_selecionada]

        if processos_fase.empty:
            filtro_label = "todos os clientes" if cliente_selecionado == "📌 Todos os Clientes" else cliente_selecionado
            st.warning(f"Nenhum processo encontrado para {filtro_label} na fase '{fase_selecionada}'.")
            return

        numeros_processos = processos_fase["numero"].tolist()
        prazos_cliente = prazos_cliente[prazos_cliente["processo"].isin(numeros_processos)]

    # Se nenhum prazo encontrado (mesmo com "Todas as Fases")
    if prazos_cliente.empty:
        filtro_label = "todos os clientes" if cliente_selecionado == "📌 Todos os Clientes" else cliente_selecionado
        st.warning(f"Nenhum prazo encontrado para {filtro_label}.")
        return

    # ===== APLICAR FILTRO DE STATUS =====
    if status_filtro == "Apenas Abertos":
        prazos_cliente = prazos_cliente[(~prazos_cliente["concluido"]) & (~prazos_cliente["arquivado"])]
    elif status_filtro == "Apenas Concluídos":
        prazos_cliente = prazos_cliente[prazos_cliente["concluido"]]
    # Se "Todos", mantém todos os prazos (já filtrado por cliente e fase)

    if prazos_cliente.empty:
        st.warning(f"Nenhum prazo encontrado com o filtro '{status_filtro}'.")
        return

    # Atualizar lista de processos para mostrar apenas os que têm prazos
    processos_com_prazos = prazos_cliente["processo"].unique().tolist()
    if fase_selecionada == "Todas as Fases":
        processos_cliente = processos_cliente[processos_cliente["numero"].isin(processos_com_prazos)]

    # ===== MÉTRICAS GERAIS =====
    col1, col2, col3, col4 = st.columns(4)

    # Mostrar label apropriado para cliente
    cliente_label = "Todos os Clientes" if cliente_selecionado == "📌 Todos os Clientes" else cliente_selecionado
    col1.metric("👤 Cliente", cliente_label)
    col2.metric("⚖️ Processos", len(processos_cliente))
    col3.metric("📋 Total de Prazos", len(prazos_cliente))

    # Métricas de status
    if status_filtro == "Todos":
        prazos_abertos = prazos_cliente[(~prazos_cliente["concluido"]) & (~prazos_cliente["arquivado"])]
        prazos_concluidos = prazos_cliente[prazos_cliente["concluido"]]
        col4.metric("📊 Status", f"{len(prazos_abertos)} abertos | {len(prazos_concluidos)} concluídos")
    elif status_filtro == "Apenas Abertos":
        col4.metric("🔴 Em Aberto", len(prazos_cliente))
    else:  # Apenas Concluídos
        col4.metric("✅ Concluídos", len(prazos_cliente))

    st.divider()

    # ===== SEPARAR ABERTOS E CONCLUÍDOS PARA DISPLAY =====
    prazos_abertos_display = prazos_cliente[(~prazos_cliente["concluido"]) & (~prazos_cliente["arquivado"])]
    prazos_concluidos_display = prazos_cliente[prazos_cliente["concluido"]]

    # ===== TÍTULO PRINCIPAL =====
    if status_filtro == "Todos":
        st.markdown("### 📊 Relatório de Prazos")
        st.caption(f"Total: {len(prazos_abertos_display)} abertos | {len(prazos_concluidos_display)} concluídos")
    elif status_filtro == "Apenas Abertos":
        st.markdown("### 🔴 Prazos em Aberto")
        st.caption(f"Total: {len(prazos_cliente)} prazos")
    else:
        st.markdown("### ✅ Prazos Concluídos")
        st.caption(f"Total: {len(prazos_cliente)} prazos (clique no 🔍 para editar e registrar data)")

    # ===== EXIBIR PRAZOS =====
    if prazos_cliente.empty:
        st.info("Nenhum prazo encontrado com este filtro.")
    else:
        # Preparar dados para exibição
        if status_filtro == "Todos":
            # Combinar abertos e concluídos, abertos primeiro
            todos_prazos = pd.concat([prazos_abertos_display, prazos_concluidos_display], ignore_index=True)
            todos_prazos = enriquecer(todos_prazos).sort_values("data_fatal")
        elif status_filtro == "Apenas Abertos":
            todos_prazos = enriquecer(prazos_abertos_display).sort_values("data_fatal")
        else:
            todos_prazos = prazos_concluidos_display.sort_values("data_fatal", ascending=False)

        # Cabeçalho da tabela
        col_faixa, col_prazo, col_papel, col_processo, col_data, col_resp, col_status, col_acao = st.columns([1, 1.8, 1.2, 1.3, 1.2, 1.2, 1.2, 0.5])

        with col_faixa:
            if status_filtro == "Todos":
                st.markdown("**Urgência**")
            else:
                st.markdown("**Status**")
        with col_prazo:
            st.markdown("**Prazo**")
        with col_papel:
            st.markdown("**Papel**")
        with col_processo:
            st.markdown("**Processo**")
        with col_data:
            st.markdown("**Data Fatal**")
        with col_resp:
            st.markdown("**Responsável**")
        with col_status:
            st.markdown("**Conclusão**")
        with col_acao:
            st.markdown("**Ação**")

        st.divider()

        # Exibir cada prazo
        for idx, (_, row) in enumerate(todos_prazos.iterrows()):
            col_faixa, col_prazo, col_papel, col_processo, col_data, col_resp, col_status, col_acao = st.columns([1, 1.8, 1.2, 1.3, 1.2, 1.2, 1.2, 0.5])

            # Buscar papel do cliente no df_processos
            papel_cliente = "—"
            if row["processo"] and not df_processos.empty:
                proc_match = df_processos[df_processos["numero"] == row["processo"]]
                if not proc_match.empty:
                    papel_cli = proc_match.iloc[0].get("papel_cliente", "")
                    papel_cliente = papel_cli if papel_cli and pd.notna(papel_cli) else "—"

            with col_faixa:
                if status_filtro == "Todos" and not row.get("concluido"):
                    st.caption(row.get("faixa", "—"))
                elif row.get("concluido"):
                    st.caption("✅")
                else:
                    st.caption("🔴")

            with col_prazo:
                st.caption(row["titulo"])

            with col_papel:
                st.caption(f"📋 {papel_cliente}")

            with col_processo:
                st.caption(str(row["processo"]) if row["processo"] else "—")

            with col_data:
                st.caption(formatar_data_brasil(row["data_fatal"]))

            with col_resp:
                st.caption(row["responsavel"])

            with col_status:
                if row.get("concluido"):
                    if pd.notna(row.get("concluido_em")):
                        data_conc = pd.to_datetime(row["concluido_em"]).strftime("%d/%m/%Y")
                        st.caption(f"✅ {data_conc}")
                    else:
                        st.caption("✅ (sem data)")
                else:
                    st.caption("🔴 Aberto")

            with col_acao:
                if st.button("🔍", key=f"btn_rel_cliente_fase_{row['id']}", help="Abrir prazo", use_container_width=True):
                    st.session_state.abrir_prazo_id = int(row["id"])
                    st.rerun()

    st.divider()

    # ===== EXPORTAR RELATÓRIO =====
    st.markdown("### 📥 Exportar Relatório")

    try:
        # Se "Todos os Clientes" foi selecionado, usar nome genérico para o arquivo
        if cliente_selecionado == "📌 Todos os Clientes":
            nome_cliente_arquivo = "Todos_os_Clientes"
            excel_path = gerar_relatorio_cliente_excel_todos(df_prazos, df_processos, fase_selecionada, status_filtro)
        else:
            nome_cliente_arquivo = cliente_selecionado.replace(' ', '_')
            excel_path = gerar_relatorio_cliente_excel(df_prazos, df_processos, cliente_selecionado, fase_selecionada, status_filtro)

        if excel_path and os.path.exists(excel_path):
            with open(excel_path, "rb") as f:
                st.download_button(
                    label="📊 Baixar em Excel",
                    data=f.read(),
                    file_name=f"relatorio_{nome_cliente_arquivo}_{fase_selecionada.replace(' ', '_')}_{pd.Timestamp.now(tz='America/Sao_Paulo').strftime('%d_%m_%Y')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
        else:
            st.warning("❌ Erro ao gerar Excel")
    except Exception as e:
        st.error(f"❌ Erro ao criar Excel: {str(e)}")

def gerar_excel_processos_fase(lista: pd.DataFrame, titulo: str, nome_aba: str = "Processos por fase"):
    """Excel com título, cabeçalho azul, filtro e impressão em uma folha de largura."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.properties import PageSetupProperties
    import tempfile

    wb = Workbook()
    ws = wb.active
    ws.title = "".join(c for c in nome_aba if c not in "/\\?*[]:")[:31] or "Relatório"
    colunas = list(lista.columns)
    n = len(colunas)

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n)
    cel_titulo = ws.cell(row=1, column=1, value=titulo)
    cel_titulo.font = Font(bold=True, size=14, color="1f4788")
    cel_titulo.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 26

    borda = Side(style="thin", color="BFBFBF")
    border = Border(left=borda, right=borda, top=borda, bottom=borda)
    fill_cab = PatternFill(start_color="1f4788", end_color="1f4788", fill_type="solid")
    fill_zebra = PatternFill(start_color="F2F2F2", end_color="F2F2F2", fill_type="solid")

    for j, nome in enumerate(colunas, 1):
        cell = ws.cell(row=2, column=j, value=nome)
        cell.fill = fill_cab
        cell.font = Font(bold=True, color="FFFFFF", size=12)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
        larg = max([len(str(nome))] + [len(str(v)) for v in lista[nome].tolist()]) + 3
        ws.column_dimensions[get_column_letter(j)].width = min(max(larg, 14), 60)

    for i, (_, linha) in enumerate(lista.iterrows(), 3):
        for j, nome in enumerate(colunas, 1):
            cell = ws.cell(row=i, column=j, value=linha[nome])
            cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            cell.border = border
            if i % 2 == 0:
                cell.fill = fill_zebra

    ws.freeze_panes = "A3"
    ws.auto_filter.ref = f"A2:{get_column_letter(n)}{max(len(lista) + 2, 3)}"

    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = "1:2"
    ws.page_margins.left = ws.page_margins.right = 0.4

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        wb.save(tmp.name)
        return tmp.name


def relatorio_processos_fase(df_processos: pd.DataFrame) -> None:
    """Processos por cliente e fase: nome do cliente, parte adversária, número e fase, com Excel."""
    st.markdown("### 🗂️ Processos por cliente e fase")
    st.caption("Nome do cliente, parte adversária, número do processo e fase. Escolha um cliente (ou todos) e a fase.")

    if df_processos is None or df_processos.empty:
        st.info("Nenhum processo cadastrado.")
        return

    base = df_processos[df_processos["ativo"]].copy() if "ativo" in df_processos.columns else df_processos.copy()

    col1, col2 = st.columns(2)
    clientes = ["Todos os clientes"] + sorted(base["cliente"].dropna().astype(str).unique().tolist())
    cliente_sel = col1.selectbox("👤 Cliente", clientes, key="rel_proc_fase_cliente")
    fase_sel = col2.selectbox("📋 Fase", ["Todas as fases"] + FASES_PROCESSO, key="rel_proc_fase_fase")

    if cliente_sel != "Todos os clientes":
        base = base[base["cliente"].astype(str) == cliente_sel]
    if fase_sel != "Todas as fases":
        base = base[base["fase"].astype(str) == fase_sel]

    if base.empty:
        st.info("Nenhum processo com esses filtros.")
        return

    papel = base["papel_cliente"].fillna("—").astype(str).values if "papel_cliente" in base.columns else ["—"] * len(base)
    lista = pd.DataFrame({
        "Cliente": base["cliente"].fillna("—").astype(str).values,
        "Papel do cliente": papel,
        "Parte adversária": base["parte_contraria"].fillna("—").astype(str).values,
        "Nº Processo": base["numero"].fillna("—").astype(str).values,
        "Fase": base["fase"].fillna("—").astype(str).values,
    }).sort_values(["Cliente", "Nº Processo"]).reset_index(drop=True)

    st.metric("Processos listados", len(lista))

    nome_cli = "Todos os clientes" if cliente_sel == "Todos os clientes" else cliente_sel
    titulo = f"Processos por fase — {nome_cli} — {fase_sel}"
    caminho = gerar_excel_processos_fase(lista, titulo)
    with open(caminho, "rb") as f:
        st.download_button(
            "📊 Baixar Excel",
            data=f.read(),
            file_name=f"processos_por_fase_{dt.date.today().strftime('%d_%m_%Y')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key="baixar_processos_fase",
        )

    st.dataframe(lista, use_container_width=True, hide_index=True)


def relatorio_prazos(df_prazos: pd.DataFrame, df_processos: pd.DataFrame) -> None:
    """Relatório único de prazos: situação, responsável, cliente, fase e período, com Excel."""
    st.markdown("### 📋 Relatório de Prazos")
    st.caption("Escolha a situação e os filtros. Os vencidos aparecem primeiro entre os abertos.")

    if df_prazos is None or df_prazos.empty:
        st.info("Nenhum prazo cadastrado.")
        return

    situacao = st.pills(
        "📌 Situação", ["Abertos", "Concluídos", "Todos"], default="Abertos", key="rel_prazos_situacao"
    ) or "Abertos"

    base = df_prazos[~df_prazos["arquivado"]].copy()
    if situacao == "Abertos":
        base = base[~base["concluido"]]
    elif situacao == "Concluídos":
        base = base[base["concluido"]]

    c1, c2, c3 = st.columns(3)
    responsavel_sel = c1.selectbox("👤 Responsável", ["Todos"] + RESPONSAVEIS, key="rel_prazos_resp")
    clientes = ["Todos os clientes"] + sorted(df_prazos["cliente"].dropna().astype(str).unique().tolist())
    cliente_sel = c2.selectbox("🏢 Cliente", clientes, key="rel_prazos_cliente")
    fase_sel = c3.selectbox("📋 Fase", ["Todas as fases"] + FASES_PROCESSO, key="rel_prazos_fase")

    periodo = None
    ini_p = fim_p = None
    if situacao == "Abertos":
        opcoes = ["Próximos 7 dias", "Próximos 30 dias", "Todos os abertos"]
        periodo = st.pills("📅 Vencimento", opcoes, default=opcoes[0], key="rel_prazos_periodo_abertos") or opcoes[0]
    elif situacao == "Concluídos":
        opcoes = ["Todos os concluídos", "Últimos 15 dias", "Últimos 30 dias", "Personalizado"]
        periodo = st.pills("📅 Data da conclusão", opcoes, default=opcoes[0], key="rel_prazos_periodo_concl") or opcoes[0]
        if periodo == "Personalizado":
            cd1, cd2 = st.columns(2)
            ini_p = cd1.date_input("De", value=hoje() - dt.timedelta(days=30), format="DD/MM/YYYY", key="rel_prazos_de")
            fim_p = cd2.date_input("Até", value=hoje(), format="DD/MM/YYYY", key="rel_prazos_ate")
    else:
        st.caption("Sem filtro de período: mostra abertos e concluídos.")

    usar_inicio = st.checkbox("📆 Mostrar a partir de uma data", key="rel_prazos_usar_inicio")
    inicio_sel = None
    if usar_inicio:
        inicio_sel = st.date_input(
            "A partir de (data fatal, ou data da conclusão nos concluídos)",
            value=hoje() - dt.timedelta(days=30), format="DD/MM/YYYY", key="rel_prazos_inicio",
        )

    # ===== FILTROS =====
    if responsavel_sel != "Todos":
        base = base[base["responsavel"] == responsavel_sel]
    if cliente_sel != "Todos os clientes":
        base = base[base["cliente"].astype(str) == cliente_sel]
    if fase_sel != "Todas as fases" and df_processos is not None and not df_processos.empty:
        numeros_fase = df_processos[df_processos["fase"] == fase_sel]["numero"].tolist()
        base = base[base["processo"].isin(numeros_fase)]

    if situacao == "Abertos" and periodo in ("Próximos 7 dias", "Próximos 30 dias") and not base.empty:
        dias = 7 if periodo == "Próximos 7 dias" else 30
        limite = pd.Timestamp(hoje() + dt.timedelta(days=dias))
        base = base[pd.to_datetime(base["data_fatal"]) <= limite]

    if situacao == "Concluídos" and periodo != "Todos os concluídos" and not base.empty:
        if periodo == "Últimos 15 dias":
            ini, fim = hoje() - dt.timedelta(days=15), hoje()
        elif periodo == "Últimos 30 dias":
            ini, fim = hoje() - dt.timedelta(days=30), hoje()
        else:
            ini, fim = ini_p, fim_p
        datas_conc = pd.to_datetime(base["concluido_em"], errors="coerce").dt.date
        base = base[[pd.notna(d) and ini <= d <= fim for d in datas_conc]]

    if usar_inicio and inicio_sel is not None and not base.empty:
        if situacao == "Concluídos":
            datas_conc = pd.to_datetime(base["concluido_em"], errors="coerce").dt.date
            base = base[[pd.notna(d) and d >= inicio_sel for d in datas_conc]]
        else:
            base = base[[d >= inicio_sel for d in base["data_fatal"]]]

    if base.empty:
        st.info("Nenhum prazo com esses filtros.")
        return

    base = (
        base.sort_values("concluido_em", ascending=False)
        if situacao == "Concluídos"
        else base.sort_values("data_fatal")
    )

    # ===== TABELA =====
    hoje_ref = hoje()
    mapa_parte, mapa_fase = {}, {}
    if df_processos is not None and not df_processos.empty:
        proc_unicos = df_processos.drop_duplicates(subset=["numero"], keep="first")
        mapa_parte = dict(zip(proc_unicos["numero"], proc_unicos["parte_contraria"]))
        mapa_fase = dict(zip(proc_unicos["numero"], proc_unicos["fase"]))

    def _txt(valor, padrao="—"):
        return padrao if valor is None or (isinstance(valor, float) and pd.isna(valor)) or str(valor).strip() in ("", "nan", "None") else str(valor)

    situacoes = []
    for concl, d in zip(base["concluido"], base["data_fatal"]):
        if concl:
            situacoes.append("✅ Concluído")
        elif d < hoje_ref:
            situacoes.append("⚠️ Vencido")
        elif d == hoje_ref:
            situacoes.append("🔴 Hoje")
        else:
            situacoes.append("")

    lista = pd.DataFrame({
        "Data fatal": pd.to_datetime(base["data_fatal"]).dt.strftime("%d/%m/%Y").values,
        "Situação": situacoes,
        "Cliente": [_txt(v) for v in base["cliente"]],
        "Parte contrária": [_txt(mapa_parte.get(p)) for p in base["processo"]],
        "Nº Processo": [_txt(p) for p in base["processo"]],
        "Fase": [_txt(mapa_fase.get(p)) for p in base["processo"]],
        "Prazo": [_txt(v) for v in base["titulo"]],
        "Responsável": [_txt(v) for v in base["responsavel"]],
    })
    if situacao != "Abertos":
        lista["Concluído em"] = pd.to_datetime(base["concluido_em"], errors="coerce").dt.strftime("%d/%m/%Y").fillna("—").values

    lista = lista.reset_index(drop=True)

    partes_titulo = [f"Relatório de prazos — {situacao}"]
    if periodo:
        partes_titulo.append(periodo)
    partes_titulo.append(cliente_sel)
    partes_titulo.append(fase_sel)
    titulo_xls = " — ".join(partes_titulo) + f" — gerado em {hoje_ref.strftime('%d/%m/%Y')}"

    st.metric("Prazos listados", len(lista))
    caminho = gerar_excel_processos_fase(lista.drop(columns=["Situação"]), titulo_xls, nome_aba="Prazos")
    with open(caminho, "rb") as arq:
        st.download_button(
            "📊 Baixar Excel",
            data=arq.read(),
            file_name=f"relatorio_prazos_{situacao.lower()}_{hoje_ref.strftime('%d_%m_%Y')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key="baixar_relatorio_prazos",
        )
    st.dataframe(lista, use_container_width=True, hide_index=True)


def relatorio_pericias(df_pericias: pd.DataFrame) -> None:
    """Relatório de perícias com filtros por situação, tipo, cliente e prazo, com Excel."""
    st.markdown("### 🔬 Perícias")
    st.caption("Filtre as perícias por situação, tipo, cliente e prazo. Baixe o Excel do que estiver na tela.")

    if df_pericias is None:
        df_pericias = pd.DataFrame(columns=COLUNAS_PERICIAS)
    base = df_pericias.copy()

    col1, col2, col3 = st.columns(3)
    situacao = col1.selectbox(
        "🎯 Situação",
        ["Em aberto", "Todas"] + STATUS_PERICIA,
        key="rel_per_situacao",
    )
    tipos = ["Todos os tipos"] + sorted(base["tipo_pericia"].dropna().astype(str).unique().tolist())
    tipo_sel = col2.selectbox("🔬 Tipo", tipos, key="rel_per_tipo")
    clientes = ["Todos os clientes"] + sorted(base["cliente"].dropna().astype(str).unique().tolist())
    cliente_sel = col3.selectbox("👤 Cliente", clientes, key="rel_per_cliente")

    periodo = st.selectbox(
        "📅 Período do prazo",
        ["Todos os prazos", "Próximos 30 dias", "Próximos 90 dias", "Últimos 30 dias", "Personalizado"],
        key="rel_per_periodo",
    )
    hj = hoje()
    if periodo == "Próximos 30 dias":
        de, ate = hj, hj + dt.timedelta(days=30)
    elif periodo == "Próximos 90 dias":
        de, ate = hj, hj + dt.timedelta(days=90)
    elif periodo == "Últimos 30 dias":
        de, ate = hj - dt.timedelta(days=30), hj
    elif periodo == "Personalizado":
        col4, col5 = st.columns(2)
        de = col4.date_input("Prazo de", value=hj - dt.timedelta(days=30), key="rel_per_de")
        ate = col5.date_input("Prazo até", value=hj + dt.timedelta(days=90), key="rel_per_ate")
    usar_periodo = periodo != "Todos os prazos"

    if situacao == "Em aberto":
        base = base[base["status"].isin(["Requisitada", "Em andamento", "Adiada"])]
    elif situacao != "Todas":
        base = base[base["status"] == situacao]

    if tipo_sel != "Todos os tipos":
        base = base[base["tipo_pericia"].astype(str) == tipo_sel]
    if cliente_sel != "Todos os clientes":
        base = base[base["cliente"].astype(str) == cliente_sel]

    if usar_periodo:
        datas = pd.to_datetime(base["data_prazo"], errors="coerce").dt.date
        base = base[datas.apply(lambda d: pd.notna(d) and de <= d <= ate)]

    if base.empty:
        if df_pericias.empty:
            st.info("Nenhuma perícia cadastrada ainda. Os filtros acima ficam disponíveis assim que houver perícias.")
        else:
            st.info("Nenhuma perícia com esses filtros.")
        return

    def fmt(d):
        return d.strftime("%d/%m/%Y") if pd.notna(d) and d is not None else "—"

    base = base.sort_values("data_prazo", na_position="last")
    lista = pd.DataFrame({
        "Prazo": base["data_prazo"].apply(fmt).values,
        "Situação": base["status"].fillna("—").astype(str).values,
        "Cliente": base["cliente"].fillna("—").astype(str).values,
        "Nº Processo": base["processo"].fillna("—").astype(str).values,
        "Tipo": base["tipo_pericia"].fillna("—").astype(str).values,
        "Perito": base["perito_responsavel"].fillna("—").astype(str).values,
        "Responsável": base["responsavel"].fillna("—").astype(str).values,
        "Requisitada em": base["data_requisicao"].apply(fmt).values,
        "Concluída em": base["data_conclusao"].apply(fmt).values,
        "Observações": base["observacoes"].fillna("").astype(str).values,
    }).reset_index(drop=True)

    st.metric("Perícias listadas", len(lista))

    titulo = f"Perícias — {situacao} — {tipo_sel} — {cliente_sel}"
    if usar_periodo:
        titulo += f" — prazo de {de.strftime('%d/%m/%Y')} a {ate.strftime('%d/%m/%Y')}"
    caminho = gerar_excel_processos_fase(lista, titulo, nome_aba="Perícias")
    with open(caminho, "rb") as f:
        st.download_button(
            "📊 Baixar Excel",
            data=f.read(),
            file_name=f"pericias_{dt.date.today().strftime('%d_%m_%Y')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key="baixar_relatorio_pericias",
        )

    st.dataframe(lista, use_container_width=True, hide_index=True)


def _data_ou_none(valor):
    """Devolve a data se houver, senão None (para os campos de data do formulário)."""
    if valor is None or pd.isna(valor):
        return None
    return valor if isinstance(valor, dt.date) else None

def editar_defesa_form(d) -> None:
    """Editor completo de uma defesa cadastrada, com salvar e excluir."""
    i = int(d["id"])
    with st.expander("✏️ Editar defesa"):
        with st.form(f"def_edit_form_{i}"):
            e1, e2 = st.columns(2)
            tipo_e = e1.selectbox(
                "Tipo de Defesa", TIPOS_DEFESA,
                index=TIPOS_DEFESA.index(d["tipo_defesa"]) if d["tipo_defesa"] in TIPOS_DEFESA else 0,
                key=f"def_edit_tipo_{i}",
            )
            resp_atual = d["responsavel"] if d["responsavel"] in RESPONSAVEIS else RESPONSAVEIS[0]
            resp_e = e2.radio("Responsável", RESPONSAVEIS, index=RESPONSAVEIS.index(resp_atual), horizontal=True, key=f"def_edit_resp_{i}")

            f1, f2 = st.columns(2)
            prazo_e = f1.date_input("Data Fatal", value=_data_ou_none(d["data_prazo"]), format="DD/MM/YYYY", key=f"def_edit_prazo_{i}")
            status_e = f2.selectbox(
                "Status", STATUS_DEFESA,
                index=STATUS_DEFESA.index(d["status"]) if d["status"] in STATUS_DEFESA else 0,
                key=f"def_edit_status_{i}",
            )

            g1, g2 = st.columns(2)
            prot_e = g1.date_input("Data do protocolo (se protocolada)", value=_data_ou_none(d["data_protocolo"]), format="DD/MM/YYYY", key=f"def_edit_prot_{i}")
            proc_e = g2.text_input("Processo", value=str(d["processo"] or ""), key=f"def_edit_proc_{i}")

            desc_e = st.text_area("Descrição", value=str(d["descricao"] or ""), key=f"def_edit_desc_{i}")
            obs_e = st.text_area("Observações", value=str(d["observacoes"] or ""), key=f"def_edit_obs_{i}")

            if st.form_submit_button("💾 Salvar alterações", type="primary", use_container_width=True):
                atualizar_defesa(i, {
                    "tipo_defesa": tipo_e,
                    "responsavel": resp_e,
                    "data_prazo": prazo_e.isoformat() if prazo_e else None,
                    "status": status_e,
                    "data_protocolo": prot_e.isoformat() if prot_e else None,
                    "processo": proc_e.strip() or None,
                    "descricao": desc_e or None,
                    "observacoes": obs_e or None,
                })
                st.session_state.aviso = "✅ Defesa atualizada!"
                st.rerun()

        if st.button("🗑️ Excluir esta defesa", key=f"def_del_{i}"):
            excluir_defesa(i)
            st.session_state.aviso = "🗑️ Defesa excluída."
            st.rerun()

def relatorio_defesas(df_defesas: pd.DataFrame) -> None:
    """Relatório de defesas: a fazer, protocoladas e canceladas, com filtros e Excel."""
    st.markdown("### 🛡️ Defesas")
    st.caption("Filtre as defesas por situação, tipo, cliente e prazo. Baixe o Excel do que estiver na tela.")

    if df_defesas is None:
        df_defesas = pd.DataFrame(columns=COLUNAS_DEFESAS)
    base = df_defesas.copy()

    col1, col2, col3 = st.columns(3)
    situacao = col1.selectbox("🎯 Situação", ["A fazer", "Todas"] + STATUS_DEFESA[1:], key="rel_def_situacao")
    tipos = ["Todos os tipos"] + sorted(base["tipo_defesa"].dropna().astype(str).unique().tolist())
    tipo_sel = col2.selectbox("🛡️ Tipo", tipos, key="rel_def_tipo")
    clientes = ["Todos os clientes"] + sorted(base["cliente"].dropna().astype(str).unique().tolist())
    cliente_sel = col3.selectbox("👤 Cliente", clientes, key="rel_def_cliente")

    periodo = st.selectbox(
        "📅 Período do prazo",
        ["Todos os prazos", "Próximos 30 dias", "Próximos 90 dias", "Últimos 30 dias", "Personalizado"],
        key="rel_def_periodo",
    )
    hj = hoje()
    if periodo == "Próximos 30 dias":
        de, ate = hj, hj + dt.timedelta(days=30)
    elif periodo == "Próximos 90 dias":
        de, ate = hj, hj + dt.timedelta(days=90)
    elif periodo == "Últimos 30 dias":
        de, ate = hj - dt.timedelta(days=30), hj
    elif periodo == "Personalizado":
        col4, col5 = st.columns(2)
        de = col4.date_input("Prazo de", value=hj - dt.timedelta(days=30), key="rel_def_de")
        ate = col5.date_input("Prazo até", value=hj + dt.timedelta(days=90), key="rel_def_ate")
    usar_periodo = periodo != "Todos os prazos"

    if situacao != "Todas":
        base = base[base["status"] == situacao]
    if tipo_sel != "Todos os tipos":
        base = base[base["tipo_defesa"].astype(str) == tipo_sel]
    if cliente_sel != "Todos os clientes":
        base = base[base["cliente"].astype(str) == cliente_sel]
    if usar_periodo:
        datas = pd.to_datetime(base["data_prazo"], errors="coerce").dt.date
        base = base[datas.apply(lambda d: pd.notna(d) and de <= d <= ate)]

    if base.empty:
        if df_defesas.empty:
            st.info("Nenhuma defesa cadastrada ainda. Os filtros acima ficam disponíveis assim que houver defesas.")
        else:
            st.info("Nenhuma defesa com esses filtros.")
        return

    def fmt(d):
        return d.strftime("%d/%m/%Y") if d is not None and pd.notna(d) else "—"

    base = base.sort_values("data_prazo", na_position="last")
    lista = pd.DataFrame({
        "Prazo": base["data_prazo"].apply(fmt).values,
        "Situação": base["status"].fillna("—").astype(str).values,
        "Cliente": base["cliente"].fillna("—").astype(str).values,
        "Nº Processo": base["processo"].fillna("—").astype(str).values,
        "Tipo": base["tipo_defesa"].fillna("—").astype(str).values,
        "Responsável": base["responsavel"].fillna("—").astype(str).values,
        "Protocolada em": base["data_protocolo"].apply(fmt).values,
        "Observações": base["observacoes"].fillna("").astype(str).values,
    }).reset_index(drop=True)

    st.metric("Defesas listadas", len(lista))

    titulo = f"Defesas — {situacao} — {tipo_sel} — {cliente_sel}"
    if usar_periodo:
        titulo += f" — prazo de {de.strftime('%d/%m/%Y')} a {ate.strftime('%d/%m/%Y')}"
    caminho = gerar_excel_processos_fase(lista, titulo, nome_aba="Defesas")
    with open(caminho, "rb") as f:
        st.download_button(
            "📊 Baixar Excel",
            data=f.read(),
            file_name=f"defesas_{dt.date.today().strftime('%d_%m_%Y')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key="baixar_relatorio_defesas",
        )

    st.dataframe(lista, use_container_width=True, hide_index=True)


def relatórios_dashboard(df_prazos: pd.DataFrame, df_processos: pd.DataFrame, df_audiencias: pd.DataFrame, df_pericias: pd.DataFrame = None, df_defesas: pd.DataFrame = None) -> None:
    """Relatórios: prazos (um relatório só), audiências, processos por cliente e fase e perícias."""
    st.markdown("# 📊 Relatórios")
    st.caption("Extraia pautas e relatórios de seu sistema")

    tab1, tab2, tab3, tab4, tab5 = st.tabs(["📋 Prazos", "📅 Audiências", "🗂️ Processos", "🔬 Perícias", "🛡️ Defesas"])

    with tab1:
        relatorio_prazos(df_prazos, df_processos)

    with tab2:
        relatorio_audiencias(df_audiencias)

    with tab3:
        relatorio_processos_fase(df_processos)

    with tab4:
        relatorio_pericias(df_pericias)

    with tab5:
        relatorio_defesas(df_defesas)


def gerenciar_clientes(df_processos: pd.DataFrame, df_prazos: pd.DataFrame) -> None:
    """Gerencia visualização de clientes (catálogo)."""
    st.subheader("👤 Cadastro de Clientes")

    if df_processos.empty:
        st.info("Nenhum cliente cadastrado.")
        return

    processos_ativos = df_processos[df_processos["ativo"]].copy()

    if processos_ativos.empty:
        st.info("Nenhum cliente ativo.")
        return

    # Obter lista única de clientes com seus processos
    clientes_unicos = sorted(processos_ativos["cliente"].dropna().unique())

    # ===== SEÇÃO DE CONSOLIDAÇÃO =====
    with st.expander("🔧 Consolidar Clientes (Duplicados/Renomear)", expanded=False):
        st.markdown("#### Mesclar ou Renomear Clientes")
        st.caption("Use esta seção para consolidar clientes duplicados ou corrigir nomes")

        col1, col2 = st.columns(2)
        with col1:
            cliente_origem = st.selectbox(
                "Cliente a ser mesclado/renomeado:",
                clientes_unicos,
                key="cliente_consolidacao_origem"
            )

        with col2:
            nova_nome = st.text_input(
                "Novo nome do cliente:",
                value=cliente_origem,
                key="cliente_consolidacao_novo"
            )

        if cliente_origem != nova_nome:
            processos_origem = processos_ativos[processos_ativos["cliente"] == cliente_origem]
            prazos_origem = df_prazos[df_prazos["cliente"] == cliente_origem]

            st.info(f"📋 Este cliente tem {len(processos_origem)} processo(s) e {len(prazos_origem)} prazo(s)")

            if st.button("✅ Consolidar cliente", type="primary", use_container_width=True):
                try:
                    # Atualizar todos os processos
                    for idx, proc in processos_origem.iterrows():
                        atualizar_processo(proc["id"], {"cliente": nova_nome})

                    # Atualizar todos os prazos
                    for idx, prazo in prazos_origem.iterrows():
                        atualizar_prazo(prazo["id"], {"cliente": nova_nome})

                    st.success(f"✅ Cliente '{cliente_origem}' renomeado para '{nova_nome}'")
                    st.info(f"✓ {len(processos_origem)} processo(s) atualizado(s)")
                    st.info(f"✓ {len(prazos_origem)} prazo(s) atualizado(s)")
                    carregar_processos.clear()
                    carregar_prazos.clear()
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Erro ao consolidar: {str(e)}")

    st.divider()

    for cliente in clientes_unicos:
        processos_cliente = processos_ativos[processos_ativos["cliente"] == cliente].sort_values("numero")
        total_processos = len(processos_cliente)

        # Contar prazos por status
        prazos_cliente = df_prazos[df_prazos["cliente"] == cliente]
        prazos_abertos = prazos_cliente[~prazos_cliente["concluido"] & ~prazos_cliente["arquivado"]]
        prazos_concluidos = prazos_cliente[prazos_cliente["concluido"]]

        qtd_abertos = len(prazos_abertos)
        qtd_concluidos = len(prazos_concluidos)

        titulo_expander = f"👤 **{cliente}** | ⚖️ {total_processos} | 📋 {qtd_abertos} | ✅ {qtd_concluidos}"

        with st.expander(titulo_expander, expanded=False):
            st.markdown("**Processos do Cliente:**")

            for idx, proc in processos_cliente.iterrows():
                col1, col2, col3 = st.columns([2, 2, 1])

                with col1:
                    st.markdown(f"**{proc['numero']}**")

                with col2:
                    st.caption(f"⚔️ {proc['parte_contraria']}")

                with col3:
                    prazos_proc = df_prazos[df_prazos["processo"] == proc["numero"]]
                    prazos_abertos_proc = prazos_proc[~prazos_proc["concluido"] & ~prazos_proc["arquivado"]]
                    st.metric("Prazos", len(prazos_abertos_proc), label_visibility="collapsed")

            st.divider()
            st.markdown("**📝 Detalhes por Processo:**")

            for idx, proc in processos_cliente.iterrows():
                with st.expander(f"📌 {proc['numero']}", expanded=False):
                    col1, col2 = st.columns(2)

                    with col1:
                        st.markdown("**Informações:**")
                        st.write(f"🔹 **Nº:** `{proc['numero']}`")
                        st.write(f"👤 **Cliente:** {proc['cliente']}")
                        st.write(f"⚔️ **Adversário:** {proc['parte_contraria']}")
                        if proc["descricao"]:
                            st.write(f"📌 **Descrição:** {proc['descricao']}")

                    with col2:
                        prazos_proc = df_prazos[df_prazos["processo"] == proc["numero"]]
                        if not prazos_proc.empty:
                            st.markdown("**Prazos Associados:**")
                            for p_idx, prazo in prazos_proc.iterrows():
                                status = "✅" if prazo["concluido"] else "📋"
                                st.caption(f"{status} {prazo['titulo']}")
                        else:
                            st.info("Nenhum prazo associado")

def abrir_janela(nome: str) -> None:
    """Callback dos botões de cadastro: marca qual janela abrir."""
    st.session_state.janela_aberta = nome
    st.session_state.lancar_prazo_processo = None
    st.session_state.despacho_resultado = None

def formulario_novo_processo() -> None:
    v = st.session_state.form_v
    with st.form("proc"):
        # ===== NÚMERO DO PROCESSO =====
        numero = st.text_input("Nº CNJ *", value="", placeholder="0000000-00.0000.0.00.0000", key=f"pnumero_{v}")

        st.divider()
        st.markdown("### 👤 Partes do Processo")

        # ===== CLIENTE E SEU PAPEL =====
        col_cliente1, col_cliente2 = st.columns(2)
        with col_cliente1:
            cliente = st.text_input("Cliente *", value="", key=f"pcliente_{v}")
        with col_cliente2:
            papel_cliente = st.selectbox(
                "Papel do Cliente *",
                PAPEIS_PROCESSO,
                index=0,
                key=f"ppapel_cliente_{v}"
            )

        # ===== PARTE ADVERSÁRIA E SEU PAPEL =====
        col_parte1, col_parte2 = st.columns(2)
        with col_parte1:
            parte = st.text_input("Parte Adversária *", value="", key=f"pparte_{v}")
        with col_parte2:
            papel_parte = st.selectbox(
                "Papel da Parte Adversária *",
                PAPEIS_PROCESSO,
                index=1,  # Default para "Réu"
                key=f"ppapel_parte_{v}"
            )

        st.divider()
        st.markdown("### 📋 Detalhes do Processo")

        # ===== FASE DO PROCESSO =====
        fase = st.selectbox(
            "Fase do Processo *",
            FASES_PROCESSO,
            index=0,
            key=f"pfase_{v}"
        )

        # ===== DESCRIÇÃO =====
        descricao = st.text_area("Descrição", value="", key=f"pdesc_{v}")

        # ===== OPCIONAIS: ÁREA, PROCEDIMENTO E PEDIDOS (podem ficar em branco) =====
        st.caption("Opcional: pode deixar em branco.")
        col_op1, col_op2 = st.columns(2)
        with col_op1:
            area = st.selectbox("Área", ["—"] + AREAS_PROCESSO, index=0, key=f"parea_{v}")
        with col_op2:
            procedimento = st.selectbox("Procedimento", ["—"] + PROCEDIMENTOS_PROCESSO, index=0, key=f"pproced_{v}")
        pedidos_sel = st.multiselect("Pedidos", PEDIDOS_COMUNS, default=[], key=f"ppedidos_{v}")
        pedidos_outros = st.text_input("Outros pedidos (separe por vírgula)", value="", key=f"ppedidos_outros_{v}")

        col_salvar, col_limpar = st.columns([3, 1])
        with col_limpar:
            limpar_processo = st.form_submit_button("🧹 Limpar", use_container_width=True)
        with col_salvar:
            salvar_processo = st.form_submit_button("💾 Salvar", type="primary", use_container_width=True)
        if limpar_processo:
            st.session_state.form_v += 1
            st.rerun()
        if salvar_processo:
            if numero and cliente and parte and fase:
                pedidos_lista = list(pedidos_sel) + [x.strip() for x in pedidos_outros.split(",") if x.strip()]
                # Tenta inserir com os novos campos (papel_cliente e papel_parte)
                registro = {
                    "numero": numero,
                    "cliente": cliente,
                    "papel_cliente": papel_cliente,
                    "parte_contraria": parte,
                    "papel_parte": papel_parte,
                    "fase": fase,
                    "descricao": descricao or None,
                    "ativo": True,
                    "area": None if area == "—" else area,
                    "procedimento": None if procedimento == "—" else procedimento,
                    "pedidos": ", ".join(pedidos_lista) or None,
                }

                try:
                    inserir_processo(registro)
                    st.session_state.form_v += 1
                    st.session_state.aviso = "✅ Processo salvo com sucesso!"
                    st.rerun()
                except Exception as e:
                    # Se falhar, tenta sem os novos campos (compatibilidade com schema antigo)
                    if "papel_cliente" in str(e) or "papel_parte" in str(e):
                        st.warning("⚠️ Seus novos campos ainda não estão no banco de dados. Salvando dados básicos...")
                        registro_compativel = {
                            "numero": numero,
                            "cliente": cliente,
                            "parte_contraria": parte,
                            "fase": fase,
                            "descricao": descricao or None,
                            "ativo": True
                        }
                        try:
                            inserir_processo(registro_compativel)
                            st.session_state.form_v += 1
                            st.success("✅ Processo salvo (campos de papel ainda não suportados)")
                            st.info("""
                            📝 **Para salvar os papéis de cada parte (Autor, Réu, etc.), você precisa:**

                            1. Ir ao Supabase → Tabela `processos`
                            2. Adicionar 2 colunas novas:
                               - `papel_cliente` (texto)
                               - `papel_parte` (texto)
                            3. Voltar ao app e tentar novamente!
                            """)
                            st.rerun()
                        except Exception as e2:
                            st.error(f"❌ Erro ao salvar: {str(e2)}")
                    else:
                        st.error(f"❌ Erro ao salvar processo: {str(e)}")
            else:
                st.error("Preencha todos os campos obrigatórios!")

@st.dialog("📋 Novo Prazo", width="large")
def janela_novo_prazo(processos_df: pd.DataFrame) -> None:
    sidebar_novo_prazo(processos_df)

@st.dialog("📅 Nova Audiência", width="large")
def janela_nova_audiencia(processos_df: pd.DataFrame) -> None:
    sidebar_nova_audiencia(processos_df)

@st.dialog("🔬 Nova Perícia", width="large")
def janela_nova_pericia(processos_df: pd.DataFrame) -> None:
    sidebar_nova_pericia(processos_df)

@st.dialog("🛡️ Nova Defesa", width="large")
def janela_nova_defesa(processos_df: pd.DataFrame) -> None:
    sidebar_nova_defesa(processos_df)

@st.dialog("📌 Demanda Administrativa", width="large")
def janela_demanda_admin() -> None:
    sidebar_demanda_admin()

@st.dialog("⚖️ Novo Processo", width="large")
def janela_novo_processo() -> None:
    formulario_novo_processo()

# ===== LEITURA DE DESPACHO (regras, sem IA e sem enviar o texto para fora) =====
# Cada regra: (código do atalho, padrões procurados no texto sem acentos, prazo legal em dias úteis ou None)
REGRAS_DESPACHO = [
    # ===== DIREITO TRABALHISTA: RECURSOS =====
    ("CONTR-REC-REVISTA", [r"contrarraz\w*.{0,80}revista", r"recurso de revista"], 15),  # TST
    ("CONTR-RO", [r"contrarraz\w*.{0,80}ordinario", r"contra ordinaria"], 8),
    ("CONTR-AGRAVO", [r"contrarraz\w*.{0,80}agravo", r"contra agravo"], 8),

    # ===== DIREITO TRABALHISTA: EMBARGOS =====
    ("EMB-DECL", [r"embargos de declarac", r"embargos declarator"], 5),
    ("CONTR-EMB", [r"contrarraz\w*.{0,80}embargo", r"contra embargos"], 5),

    # ===== DIREITO TRABALHISTA: PETIÇÕES INICIAIS =====
    ("EMEND-INI", [r"(emend|complement)\w*.{0,40}inicial", r"emenda a inicial"], 15),
    ("REPLICA", [r"replica", r"(manifest|diga)\w*.{0,60}contestac", r"sobre a contestac"], 15),

    # ===== DIREITO TRABALHISTA: PROVAS =====
    ("SPEC-PROV", [r"especific\w*.{0,40}provas", r"provas que pretende\w* produzir", r"provas a produzir"], None),
    ("ROL-TEST", [r"rol de testemunhas", r"arrol\w* testemunhas"], None),
    ("QUESITOS", [r"quesitos", r"assistente tecnico"], 15),
    ("MANIF-LAUDO", [r"(manifest|diga)\w*.{0,60}laudo", r"sobre o laudo", r"laudo pericial"], 15),

    # ===== DIREITO TRABALHISTA: CÁLCULOS =====
    ("CALC-LIQ", [r"(manifest|diga)\w*.{0,60}calculo", r"sobre os calculos", r"calculos apresentados", r"calculo liquido"], None),
    ("IMP-CALC", [r"impugn\w*.{0,40}calculo", r"impugnar calculo"], None),

    # ===== DIREITO TRABALHISTA: CUMPRIMENTO =====
    ("CUMP-SENT", [r"cumprimento de sentenca", r"cumprimento da sentenca", r"execuc\w* da sentenca"], None),
    ("IMP-CUMP", [r"impugn\w*.{0,40}cumprimento", r"impugn\w*.{0,40}execuc"], 15),
    ("REQUISICAO-RPV", [r"requisic\w*.{0,30}pequeno valor", r"rpv", r"requisicao de rpv"], None),

    # ===== DIREITO TRABALHISTA: ACORDOS =====
    ("ACORDO", [r"acordo", r"concilia\w*", r"homologa\w* acordo"], None),
    ("CONTR-ACORDO", [r"contrarraz\w*.{0,60}acordo", r"contra acordo"], 5),

    # ===== DIREITO TRABALHISTA: RAZÕES FINAIS =====
    ("RAZ-FIN", [r"memoriais", r"alegacoes finais", r"razoes finais"], 15),
    ("CONTR-RAZ-FIN", [r"contrarraz\w*.{0,80}memorial", r"contrarraz\w*.{0,80}final"], 15),

    # ===== DIREITO TRABALHISTA: DOCUMENTOS =====
    ("CONTR-DOC", [r"(manifest|diga)\w*.{0,60}documentos", r"sobre os documentos", r"documentos juntados"], None),
    ("PET-JUNT", [r"\bjunt(e|em|ar|ando)\b", r"\bcomprov(e|em|ar)\b", r"traga\w* aos autos", r"apresent\w* (o |os )?documento"], None),

    # ===== DIREITO TRABALHISTA: AUDIÊNCIAS =====
    ("TERMO-AUD", [r"audiencia.{0,80}(designo|designada|marcada|para o dia|redesign|adiada)", r"designo audiencia", r"intimacao para audiencia"], None),
    ("CONTR-AUDIENCIA", [r"(manifest|diga)\w*.{0,60}audiencia", r"sobre audiencia"], None),

    # ===== DIREITO TRABALHISTA: SENTENÇAS =====
    ("SENTENCA", [r"sentenca.{0,200}(publica|registra|extingo|julgo)", r"julgo (procedente|improcedente|parcial)", r"extingo o processo"], 15),

    # ===== GENÉRICO =====
    ("INDIC-BENS", [r"indi\w*.{0,30}bens", r"bens (passiveis de|a) penhora"], None),
    ("PED-SUSP", [r"suspens\w* (do|o) (processo|feito)"], None),
    ("MANIF", [r"manifeste-se", r"manifestem-se", r"\bdiga\b", r"\bdigam\b", r"para (que )?(se )?manifest", r"vista (a|as) parte", r"\binform(e|em|ar)\b", r"intime\w*.{0,60}para"], None),
]

_NUMEROS_EXTENSO = {
    "um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7,
    "oito": 8, "nove": 9, "dez": 10, "onze": 11, "doze": 12, "treze": 13, "catorze": 14, "quatorze": 14,
    "quinze": 15, "dezesseis": 16, "dezessete": 17, "dezoito": 18, "dezenove": 19, "vinte": 20,
    "trinta": 30, "quarenta": 40, "quarenta e cinco": 45, "sessenta": 60, "noventa": 90,
}

def _dias_no_texto(texto_norm: str) -> list[str]:
    """Encontra prazos em dias escritos no despacho (ex.: 'prazo de 10 dias', 'quinze dias úteis')."""
    extenso = "|".join(sorted(_NUMEROS_EXTENSO, key=len, reverse=True))
    padrao = rf"\b(\d{{1,3}}|{extenso})\s*(?:\([^)]{{0,30}}\)\s*)?(dias?(?:\s+uteis|\s+corridos)?|horas)\b"
    achados = []
    for m in re.finditer(padrao, texto_norm):
        n = m.group(1)
        n = int(n) if n.isdigit() else _NUMEROS_EXTENSO[n]
        unidade = m.group(2).replace("dia ", "dias ").replace("uteis", "úteis")
        rotulo = f"{n} {unidade if unidade != 'dia' else 'dia'}"
        if rotulo not in achados:
            achados.append(rotulo)
    return achados

def _frases(texto: str) -> list[str]:
    partes = re.split(r"(?<=[.;:!?])\s+|\n+", texto)
    return [p.strip() for p in partes if len(p.strip()) > 3]

def interpretar_despacho(texto: str, processos_df: pd.DataFrame) -> dict:
    """
    Lê o despacho e devolve:
    - processo: número encontrado no texto e cadastrado no app (ou None)
    - sugestoes: lista de possíveis prazos, ordenados por relevância
      * Prazos do CLIENTE primeiro (análise prioritária)
      * Prazos da PARTE CONTRÁRIA depois (claramente indicados)
    """
    texto_norm = remover_acentos(texto)
    frases = _frases(texto)
    frases_norm = [remover_acentos(f) for f in frases]
    dias_gerais = _dias_no_texto(texto_norm)

    # Processo pelo número CNJ (com ou sem pontuação)
    processo = None
    for m in re.finditer(r"\d{7}-?\d{2}\.?\d{4}\.?\d\.?\d{2}\.?\d{4}", texto):
        digitos = re.sub(r"\D", "", m.group(0))
        if not processos_df.empty:
            achado = processos_df[processos_df["numero"].fillna("").str.replace(r"\D", "", regex=True) == digitos]
            if not achado.empty:
                processo = achado.iloc[0]["numero"]
                break

    sugestoes = []
    for codigo, padroes, prazo_legal in REGRAS_DESPACHO:
        posicao = None
        for padrao in padroes:
            m = re.search(padrao, texto_norm)
            if m and (posicao is None or m.start() < posicao):
                posicao = m.start()
        if posicao is None:
            continue

        # Frase do despacho onde a regra apareceu
        trecho = ""
        for f, fn in zip(frases, frases_norm):
            if any(re.search(p, fn) for p in padroes):
                trecho = f
                break

        dias_trecho = _dias_no_texto(remover_acentos(trecho)) if trecho else []
        if dias_trecho:
            prazo_txt = f"{dias_trecho[0]} (indicado no despacho)"
        elif dias_gerais:
            prazo_txt = f"{dias_gerais[0]} (indicado no despacho)"
        elif prazo_legal:
            prazo_txt = f"{prazo_legal} dias úteis (prazo legal — conferir)"
        else:
            prazo_txt = "5 dias úteis se não houver prazo expresso (art. 218, § 3º, CPC — conferir)"

        # ✨ NOVO: Detectar se é prazo da PARTE CONTRÁRIA
        é_parte_contraria = codigo.startswith("CONTR-")

        # ✨ NOVO: Adicionar indicador visual e contexto
        titulo_display = ATALHOS.get(codigo) or TITULOS_EXTRAS_DESPACHO.get(codigo, codigo)
        if é_parte_contraria:
            titulo_display = f"⚖️ PARTE CONTRÁRIA: {titulo_display}"
        else:
            titulo_display = f"📋 NOSSO PRAZO: {titulo_display}"

        sugestoes.append({
            "codigo": codigo,
            "titulo": titulo_display,
            "prazo": prazo_txt,
            "trecho": trecho,
            "posicao": posicao,
            "é_parte_contraria": é_parte_contraria,  # ✨ NOVO: Flag para ordenação
        })

    # ✨ NOVO: ORDENAR PARA PRIORIZAR CLIENTE
    # 1. Prazos nossos (cliente) primeiro, mais específicos e na ordem do texto
    # 2. Depois prazos da parte contrária
    # 3. "Manifestação" genérica sempre por último
    sugestoes.sort(key=lambda x: (
        x["é_parte_contraria"],  # False (nossos) vem antes de True (contrária)
        x["codigo"] == "MANIF",   # Manifestação genérica sempre por último
        x["posicao"]              # Ordem de aparição no texto
    ))

    return {"processo": processo, "sugestoes": sugestoes}

def _observacao_sugerida(sugestao: dict) -> str:
    """Gera observação sugerida com contexto adicional para prazos da parte contrária."""
    linhas = [f"⏱️ Prazo: {sugestao['prazo']}"]

    # ✨ NOVO: Adicionar contexto quando é parte contrária
    if sugestao.get("é_parte_contraria"):
        linhas.append("⚖️ **Prazo da PARTE CONTRÁRIA** — apenas para acompanhamento")
    else:
        linhas.append("✅ **Nosso prazo** — ação esperada")

    if sugestao["trecho"]:
        linhas.append(f"📄 Despacho: {sugestao['trecho']}")
    return "\n".join(linhas)

def ler_despacho() -> None:
    """Callback do botão Interpretar."""
    st.session_state.despacho_resultado = interpretar_despacho(
        st.session_state.get("texto_despacho", ""),
        st.session_state.get("_processos_despacho", pd.DataFrame()),
    )

@st.dialog("📝 Colar Despacho", width="large")
def janela_despacho(processos_df: pd.DataFrame) -> None:
    st.session_state["_processos_despacho"] = processos_df

    st.text_area(
        "Cole aqui o texto do despacho (ou da intimação):",
        key="texto_despacho",
        height=180,
        placeholder="Ex.: Intimem-se as partes para que, no prazo de 10 dias, manifestem-se acerca das provas que pretendem produzir...",
    )
    st.button("🔎 Interpretar despacho", type="primary", use_container_width=True, on_click=ler_despacho)

    resultado = st.session_state.get("despacho_resultado")
    if not resultado:
        st.caption("💡 As datas você preenche no formulário. O app sugere o título, o processo e as observações.")
        return

    st.divider()

    if not resultado["sugestoes"]:
        st.warning("Não identifiquei um prazo específico neste texto. Escolha o título manualmente abaixo.")
        sugestao = None
    else:
        st.markdown("#### 🎯 Possíveis prazos")
        opcoes = list(range(len(resultado["sugestoes"])))
        idx = st.radio(
            "Escolha o prazo a lançar:",
            options=opcoes,
            format_func=lambda i: f"{resultado['sugestoes'][i]['titulo']} — {resultado['sugestoes'][i]['prazo']}",
            key="sugestao_despacho_idx",
        )
        sugestao = resultado["sugestoes"][idx]

    if resultado["processo"]:
        st.success(f"📌 Processo identificado no texto: **{resultado['processo']}**")
    else:
        st.info("Número do processo não encontrado no texto (ou não cadastrado). Busque o processo abaixo.")

    st.markdown("#### ➕ Lançar Prazo")
    sidebar_novo_prazo(
        processos_df,
        processo_fixo=resultado["processo"],
        titulo_fixo=sugestao["titulo"] if sugestao else None,
        obs_inicial=_observacao_sugerida(sugestao) if sugestao else "",
    )

def definir_lancar_prazo(numero: str | None) -> None:
    """Callback: abre (numero) ou fecha (None) o formulário de prazo dentro da janela de processos."""
    st.session_state.lancar_prazo_processo = numero

@st.dialog("🗂️ Processos Cadastrados", width="large")
def janela_processos(df_processos: pd.DataFrame, df_prazos: pd.DataFrame) -> None:
    numero = st.session_state.get("lancar_prazo_processo")

    if numero:
        # ===== LANÇAR PRAZO NO PROCESSO ESCOLHIDO =====
        st.button(
            "🔙 Voltar à pesquisa",
            key="voltar_pesquisa_processos",
            on_click=definir_lancar_prazo,
            args=(None,),
        )

        st.markdown("### ➕ Lançar Prazo")
        sidebar_novo_prazo(df_processos, processo_fixo=numero)
    else:
        gerenciar_processos(df_processos, df_prazos)

def selecionar_menu(opcao: str) -> None:
    """Callback dos botões do menu lateral: guarda a opção escolhida."""
    st.session_state.aba_selecionada = opcao

def limpar_busca_cliente() -> None:
    """Callback para limpar a busca de cliente."""
    st.session_state.busca_temp_text = ""
    st.session_state.busca_cliente_sidebar = ""
    st.session_state.processo_abrir_automatico = None
    st.session_state.cliente_selecionado_dropdown = None
    st.session_state.sidebar_recolhida_para = None

def recolher_sidebar_no_celular() -> None:
    """
    Recolhe a barra lateral automaticamente em telas pequenas (celular),
    dando foco total à tela principal. No computador não faz nada.
    """
    import streamlit.components.v1 as components

    components.html(
        """
        <script>
        (function () {
            const pai = window.parent;
            if (!pai || pai.innerWidth > 768) return;  // só no celular
            const doc = pai.document;
            const seletores = [
                '[data-testid="stSidebarCollapseButton"] button',
                'section[data-testid="stSidebar"] [data-testid="baseButton-headerNoPadding"]',
                'section[data-testid="stSidebar"] button[kind="headerNoPadding"]'
            ];
            setTimeout(function () {
                for (const s of seletores) {
                    const botao = doc.querySelector(s);
                    if (botao) { botao.click(); break; }
                }
            }, 300);
        })();
        </script>
        """,
        height=0,
    )

def buscar_por_cliente(df_prazos: pd.DataFrame, df_audiencias: pd.DataFrame, cliente_busca: str) -> tuple:
    """
    Filtra prazos e audiências com busca INTELIGENTE e ROBUSTA:
    - Case-insensitive (maiúsculas/minúsculas)
    - Remove acentos para comparação
    - Busca parcial em múltiplos campos
    - Trata espaços extras
    """
    if not cliente_busca or cliente_busca.strip() == "":
        return df_prazos, df_audiencias

    busca_lower = cliente_busca.lower().strip()
    busca_sem_acentos = remover_acentos(busca_lower)

    # Filtrar prazos - busca em MÚLTIPLOS campos
    if not df_prazos.empty:
        mascara = (
            df_prazos["cliente"].fillna("").apply(remover_acentos).str.contains(busca_sem_acentos, na=False, regex=True) |
            df_prazos["cliente"].fillna("").str.lower().str.contains(busca_lower, na=False) |
            df_prazos["processo"].fillna("").str.lower().str.contains(busca_lower, na=False) |
            df_prazos["titulo"].fillna("").str.lower().str.contains(busca_lower, na=False) |
            df_prazos["descricao"].fillna("").str.lower().str.contains(busca_lower, na=False)
        )
        df_prazos_filtrados = df_prazos[mascara]
    else:
        df_prazos_filtrados = pd.DataFrame()

    # Filtrar audiências - busca em MÚLTIPLOS campos
    if not df_audiencias.empty:
        mascara_aud = (
            df_audiencias["processo"].fillna("").str.lower().str.contains(busca_lower, na=False) |
            df_audiencias["autor"].fillna("").str.lower().str.contains(busca_lower, na=False) |
            df_audiencias["reu"].fillna("").str.lower().str.contains(busca_lower, na=False) |
            df_audiencias["observacoes"].fillna("").str.lower().str.contains(busca_lower, na=False)
        )
        df_audiencias_filtradas = df_audiencias[mascara_aud]
    else:
        df_audiencias_filtradas = pd.DataFrame()

    return df_prazos_filtrados, df_audiencias_filtradas

def _definir_cor_prazo(prazo: dict) -> tuple[str, str, str]:
    """
    Define cor, emoji e texto de urgência baseado no status do prazo.
    Retorna: (cor_hex, emoji, texto_urgencia)
    """
    if prazo['concluido']:
        return "#2ecc71", "✅", "CONCLUÍDO"

    faixa = prazo.get('faixa', 'Futuro')

    if faixa == "Vencido":
        return "#e74c3c", "🔴", "VENCIDO"
    elif faixa == "Hoje":
        return "#e67e22", "🟠", "VENCE HOJE"
    elif faixa == "Até 3 dias":
        return "#f39c12", "🟡", "ATENÇÃO: 3 DIAS"
    elif faixa == "Até 7 dias":
        return "#3498db", "🔵", "7 DIAS"
    else:
        return "#95a5a6", "🟢", "EM DIA"

def renderizar_cards_prazos(df_prazos: pd.DataFrame, df_processos: pd.DataFrame = None) -> None:
    """
    Renderiza prazos como MINI CARDS CLICÁVEIS em GRID (5 colunas).
    Ao clicar, abre expander com TODOS os detalhes + o que precisa fazer.
    """
    if df_prazos.empty:
        st.info("📭 Nenhum prazo cadastrado.")
        return

    # Filtrar apenas prazos não arquivados
    df_exibir = df_prazos[~df_prazos["arquivado"]].copy()

    if df_exibir.empty:
        st.info("📭 Nenhum prazo ativo.")
        return

    # Enriquecer com informações de dias
    df_exibir = enriquecer(df_exibir)

    # Separar por status
    concluidos = df_exibir[df_exibir["concluido"]]
    pendentes = df_exibir[~df_exibir["concluido"]].sort_values("data_fatal")

    # ===== ABAS DE VISUALIZAÇÃO =====
    tab_pendentes, tab_concluidos = st.tabs([
        f"📋 Pendentes ({len(pendentes)})",
        f"✅ Concluídos ({len(concluidos)})"
    ])

    # ===== ABA PENDENTES (LAYOUT EM GRID 5 COLUNAS - ULTRA COMPACTO) =====
    with tab_pendentes:
        if pendentes.empty:
            st.success("✅ Nenhum prazo pendente!")
        else:
            # Renderizar em 5 colunas (MUITO mais compacto!)
            num_cols = 5
            cols = st.columns(num_cols, gap="small")

            for idx, (_, prazo) in enumerate(pendentes.iterrows()):
                col = cols[idx % num_cols]

                with col:
                    cor_fundo, emoji_status, texto_urgencia = _definir_cor_prazo(prazo)

                    # ===== BUSCAR PARTE CONTRÁRIA =====
                    parte_contraria = ""
                    if df_processos is not None and not df_processos.empty and prazo.get('processo'):
                        proc = df_processos[df_processos['numero'] == prazo['processo']]
                        if not proc.empty:
                            parte_contraria = proc.iloc[0]['parte_contraria']

                    # MINI CARD (ultra compacto)
                    with st.container(border=True):
                        # Emoji de status
                        st.markdown(f"<div style='font-size: 18px; line-height: 1.2;'>{emoji_status}</div>", unsafe_allow_html=True)

                        # TÍTULO GRANDE E LEGÍVEL (pelo menos 30 chars com quebra natural)
                        st.markdown(f"<div style='font-size: 12px; font-weight: bold; line-height: 1.4; word-wrap: break-word; margin: 4px 0;'>{prazo['titulo'][:35]}</div>", unsafe_allow_html=True)

                        # NOME DO CLIENTE (em destaque mas menor)
                        cliente_exib = prazo['cliente'] if prazo['cliente'] else "Sem cliente"
                        st.markdown(f"<div style='font-size: 11px; color: #666; font-weight: 500; margin: 2px 0;'>👤 {cliente_exib[:25]}</div>", unsafe_allow_html=True)

                        # ✨ PARTE CONTRÁRIA (se houver)
                        if parte_contraria:
                            st.markdown(f"<div style='font-size: 10px; color: #999; margin: 2px 0;'>⚔️ {parte_contraria[:20]}</div>", unsafe_allow_html=True)

                        # Data apenas (2 dígitos/mês)
                        data_str = prazo['data_fatal'].strftime("%d/%m")
                        st.markdown(f"<small style='color: #888;'>{data_str}</small>", unsafe_allow_html=True)

                        # Mini badge de urgência
                        st.markdown(f"<div style='background-color: {cor_fundo}; padding: 3px 6px; border-radius: 3px; text-align: center; font-size: 10px; font-weight: bold; color: white; margin: 4px 0;'>{texto_urgencia[:8]}</div>", unsafe_allow_html=True)

                        # Botão para abrir detalhes
                        if st.button("👁️ Ver", key=f"modal_{prazo['id']}", use_container_width=True, help="Clique para ver tudo"):
                            st.session_state.modal_aberta = True
                            st.session_state.id_modal = prazo['id']
                            st.session_state.modo_modal = None
                            st.rerun()

    # ===== ABA CONCLUÍDOS (GRID 5 COLUNAS) =====
    with tab_concluidos:
        if concluidos.empty:
            st.info("Nenhum prazo concluído ainda.")
        else:
            num_cols = 5
            cols = st.columns(num_cols, gap="small")

            for idx, (_, prazo) in enumerate(concluidos.iterrows()):
                col = cols[idx % num_cols]

                with col:
                    # ===== BUSCAR PARTE CONTRÁRIA =====
                    parte_contraria = ""
                    if df_processos is not None and not df_processos.empty and prazo.get('processo'):
                        proc = df_processos[df_processos['numero'] == prazo['processo']]
                        if not proc.empty:
                            parte_contraria = proc.iloc[0]['parte_contraria']

                    with st.container(border=True):
                        st.markdown(f"<div style='font-size: 18px; line-height: 1.2;'>✅</div>", unsafe_allow_html=True)
                        # TÍTULO GRANDE E LEGÍVEL (pelo menos 30 chars com quebra natural)
                        st.markdown(f"<div style='font-size: 12px; font-weight: bold; line-height: 1.4; word-wrap: break-word; margin: 4px 0;'>{prazo['titulo'][:35]}</div>", unsafe_allow_html=True)
                        # NOME DO CLIENTE (em destaque mas menor)
                        cliente_exib = prazo['cliente'] if prazo['cliente'] else "Sem cliente"
                        st.markdown(f"<div style='font-size: 11px; color: #666; font-weight: 500; margin: 2px 0;'>👤 {cliente_exib[:25]}</div>", unsafe_allow_html=True)

                        # ✨ PARTE CONTRÁRIA (se houver)
                        if parte_contraria:
                            st.markdown(f"<div style='font-size: 10px; color: #999; margin: 2px 0;'>⚔️ {parte_contraria[:20]}</div>", unsafe_allow_html=True)
                        try:
                            if pd.notna(prazo['concluido_em']):
                                data_conc = pd.Timestamp(prazo['concluido_em']).strftime("%d/%m")
                            else:
                                data_conc = "—"
                        except:
                            data_conc = "—"
                        st.markdown(f"<small style='color: #888;'>{data_conc}</small>", unsafe_allow_html=True)

                        if st.button("👁️ Ver", key=f"modal_conc_{prazo['id']}", use_container_width=True, help="Clique para ver"):
                            st.session_state.modal_aberta = True
                            st.session_state.id_modal = prazo['id']
                            st.session_state.modo_modal = None
                            st.rerun()


@st.dialog("📋 Detalhes Completos", width="large")
def modal_detalhes_prazo(prazo, id_prazo: int, df_prazos: pd.DataFrame, df_processos: pd.DataFrame) -> None:
    """Modal com detalhes completos de um prazo e ações rápidas."""

    st.markdown(f"#### {prazo['titulo']}")

    # ===== SEÇÃO 1: INFORMAÇÕES PRINCIPAIS =====
    st.subheader("📌 Informações da Tarefa")

    # ===== BUSCAR PARTE CONTRÁRIA E PAPÉIS =====
    parte_contraria = ""
    papel_cliente = "—"
    papel_parte = "—"

    if df_processos is not None and not df_processos.empty and prazo.get('processo'):
        proc = df_processos[df_processos['numero'] == prazo['processo']]
        if not proc.empty:
            parte_contraria = proc.iloc[0]['parte_contraria']
            papel_cli = proc.iloc[0].get('papel_cliente', "")
            papel_parte_val = proc.iloc[0].get('papel_parte', "")
            papel_cliente = papel_cli if papel_cli and pd.notna(papel_cli) else "—"
            papel_parte = papel_parte_val if papel_parte_val and pd.notna(papel_parte_val) else "—"

    col1, col2 = st.columns(2)
    with col1:
        st.write(f"**🔹 Processo:** `{prazo['processo']}`")
        st.write(f"**👤 Cliente:** {prazo['cliente']} | 📋 `{papel_cliente}`")
        if parte_contraria:
            st.write(f"**⚔️ Parte Contrária:** {parte_contraria} | 📋 `{papel_parte}`")
        st.write(f"**👨‍⚖️ Responsável:** {prazo['responsavel']}")
    with col2:
        st.write(f"**📅 Data Fatal:** {prazo['data_fatal'].strftime('%d/%m/%Y')}")
        prioridade_emoji = {"Alta": "🔴", "Normal": "🟡", "Baixa": "🟢"}.get(prazo['prioridade'], '⚪')
        st.write(f"**{prioridade_emoji} Prioridade:** {prazo['prioridade']}")
        st.write(f"**📝 Tipo:** {prazo['tipo']}")

    # ===== SEÇÃO 2: O QUE FAZER (OBSERVAÇÕES - DESTAQUE) =====
    st.divider()
    st.subheader("✅ O QUE PRECISA SER FEITO")

    if prazo['descricao']:
        st.success(prazo['descricao'])
    else:
        st.warning("⚠️ Nenhuma observação anotada. Clique em 'Editar' para adicionar o que precisa fazer!")

    # ===== SEÇÃO 3: INFORMAÇÕES ADICIONAIS =====
    st.divider()
    st.subheader("📊 Informações Adicionais")

    col1, col2 = st.columns(2)
    with col1:
        data_interna_str = prazo['data_interna'].strftime("%d/%m/%Y") if pd.notna(prazo['data_interna']) else "Não definido"
        st.write(f"**⏰ Prazo Interno:** {data_interna_str}")
        dias_uteis = prazo.get('dias_uteis', '?')
        st.write(f"**📅 Dias Úteis:** {dias_uteis}")
    with col2:
        faixa = prazo.get('faixa', 'Desconhecido')
        st.write(f"**🎯 Situação:** {prazo.get('situacao', faixa)}")
        if prazo['concluido']:
            try:
                if pd.notna(prazo['concluido_em']):
                    data_conc = pd.Timestamp(prazo['concluido_em']).strftime("%d/%m/%Y")
                else:
                    data_conc = "—"
            except:
                data_conc = "—"
            st.write(f"**✅ Concluído em:** {data_conc}")

    # ===== SEÇÃO 4: AÇÕES =====
    st.divider()
    st.subheader("⚙️ Ações Rápidas")

    col_acao1, col_acao2, col_acao3, col_acao4 = st.columns(4)

    with col_acao1:
        # Conclusão com data escolhida (padrão: hoje). Serve para dar baixa no dia seguinte.
        label_btn = "✅ Concluir Agora" if not prazo['concluido'] else "🔄 Re-concluir"
        tipo_btn = "primary" if not prazo['concluido'] else "secondary"
        chave_aberta = f"concl_aberta_{id_prazo}"

        if st.button(label_btn, use_container_width=True, key=f"btn_concl_{id_prazo}", type=tipo_btn):
            st.session_state[chave_aberta] = True

    if st.session_state.get(chave_aberta, False):
        st.info("📅 Escolha a data em que o prazo foi cumprido (padrão: hoje).")
        col_dt, col_ok, col_no = st.columns([2, 1, 1])
        data_conc_sel = col_dt.date_input(
            "Data da conclusão",
            value=hoje(),
            format="DD/MM/YYYY",
            key=f"concl_data_{id_prazo}",
        )
        if col_ok.button("💾 Confirmar", type="primary", use_container_width=True, key=f"concl_ok_{id_prazo}"):
            data_iso = dt.datetime.combine(data_conc_sel, dt.time(12, 0)).replace(tzinfo=TZ).isoformat()
            atualizar_campos({id_prazo: {"concluido": True, "concluido_em": data_iso}})
            carregar_prazos.clear()
            st.session_state[chave_aberta] = False
            st.session_state.aviso = f"✅ '{prazo['titulo']}' concluído em {data_conc_sel.strftime('%d/%m/%Y')}!"
            st.session_state.modal_aberta = False
            st.rerun()
        if col_no.button("❌ Cancelar", use_container_width=True, key=f"concl_no_{id_prazo}"):
            st.session_state[chave_aberta] = False
            st.rerun()

    with col_acao2:
        if st.button("✏️ Editar Prazo", use_container_width=True, key=f"btn_edit_{id_prazo}"):
            st.session_state.modo_modal = "editar_prazo"
            st.rerun()

    with col_acao3:
        if st.button("🗑️ Excluir", use_container_width=True, key=f"btn_excluir_{id_prazo}", type="secondary"):
            st.session_state.modo_modal = "confirmar_excluir"
            st.rerun()

    with col_acao4:
        if st.button("🔙 Fechar", use_container_width=True, key=f"btn_fechar_{id_prazo}"):
            st.session_state.modal_aberta = False
            st.rerun()

    # ===== MODO EDIÇÃO: TODOS OS CAMPOS DO PRAZO =====
    if st.session_state.get("modo_modal") == "editar_prazo":
        st.divider()
        st.subheader("✏️ Editar Prazo")

        with st.form(f"form_edit_prazo_{id_prazo}"):
            novo_titulo = st.text_input("Título *", value=prazo["titulo"] or "")

            # --- Processo (com dropdown para trocar se foi lançado no processo errado) ---
            processos = df_processos[df_processos["ativo"]] if df_processos is not None and not df_processos.empty else pd.DataFrame()
            numeros = list(dict.fromkeys(processos["numero"].astype(str))) if not processos.empty else []
            if prazo["processo"] not in numeros:
                numeros = [str(prazo["processo"])] + numeros
            clientes = dict(zip(df_processos["numero"].astype(str), df_processos["cliente"])) if df_processos is not None and not df_processos.empty else {}
            novo_processo = st.selectbox(
                "Processo",
                numeros,
                index=numeros.index(str(prazo["processo"])) if str(prazo["processo"]) in numeros else 0,
                format_func=lambda n: f"{n} — {clientes.get(n, prazo['cliente'])}",
                key=f"edit_proc_{id_prazo}",
            )

            col_e1, col_e2 = st.columns(2)
            with col_e1:
                novo_tipo = st.selectbox(
                    "Tipo",
                    TIPOS,
                    index=TIPOS.index(prazo["tipo"]) if prazo["tipo"] in TIPOS else 0,
                )
                novo_responsavel = st.selectbox(
                    "Responsável",
                    RESPONSAVEIS,
                    index=RESPONSAVEIS.index(prazo["responsavel"]) if prazo["responsavel"] in RESPONSAVEIS else 0,
                )
            with col_e2:
                nova_interna = st.date_input(
                    "Prazo Interno",
                    value=prazo["data_interna"] if pd.notna(prazo["data_interna"]) else None,
                    format="DD/MM/YYYY",
                )
                nova_fatal = st.date_input(
                    "Data Fatal *",
                    value=prazo["data_fatal"],
                    format="DD/MM/YYYY",
                )

            nova_prioridade = st.select_slider(
                "Prioridade",
                PRIORIDADES,
                value=prazo["prioridade"] if prazo["prioridade"] in PRIORIDADES else "Normal",
            )

            # Campo para marcar como concluído e registrar data de conclusão
            col_status1, col_status2 = st.columns(2)
            with col_status1:
                novo_concluido = st.checkbox(
                    "✅ Prazo Concluído",
                    value=prazo["concluido"] if prazo["concluido"] else False,
                    key=f"check_concl_{id_prazo}"
                )

            with col_status2:
                if novo_concluido:
                    nova_data_conclusao = st.date_input(
                        "Data de Conclusão *",
                        value=pd.to_datetime(prazo["concluido_em"]).date() if pd.notna(prazo["concluido_em"]) else None,
                        format="DD/MM/YYYY",
                        key=f"date_concl_{id_prazo}"
                    )
                else:
                    nova_data_conclusao = None

            nova_obs = st.text_area(
                "O que precisa ser feito (observações):",
                value=prazo["descricao"] or "",
                height=150,
                placeholder="Ex:\n- Buscar documentação no tribunal\n- Enviar petição até 15h\n- Anexar comprovantes\n- Ligar para cliente",
            )

            col_form1, col_form2 = st.columns(2)
            with col_form1:
                salvar = st.form_submit_button("💾 Salvar", type="primary", use_container_width=True)
            with col_form2:
                cancelar = st.form_submit_button("❌ Cancelar", use_container_width=True)

        if salvar:
            if not novo_titulo.strip() or not nova_fatal:
                st.error("Preencha o título e a data fatal!")
            elif nova_interna and nova_interna > nova_fatal:
                st.error("O prazo interno deve ser igual ou anterior à data fatal!")
            elif novo_concluido and not nova_data_conclusao:
                st.error("Se o prazo está concluído, indique a data de conclusão!")
            else:
                campos_update = {
                    "processo": novo_processo,
                    "cliente": clientes.get(novo_processo, prazo["cliente"]),
                    "titulo": novo_titulo.strip(),
                    "tipo": novo_tipo,
                    "responsavel": novo_responsavel,
                    "prioridade": nova_prioridade,
                    "data_interna": nova_interna.isoformat() if nova_interna else None,
                    "data_fatal": nova_fatal.isoformat(),
                    "descricao": nova_obs or None,
                    "concluido": novo_concluido,
                }

                # Se foi concluído, registra a data de conclusão
                if novo_concluido and nova_data_conclusao:
                    # Converte para datetime no final do dia
                    dt_conclusao = dt.datetime.combine(nova_data_conclusao, dt.time(23, 59, 59))
                    campos_update["concluido_em"] = dt_conclusao.replace(tzinfo=TZ).isoformat()
                elif not novo_concluido:
                    # Se desmarcar concluído, limpa a data de conclusão
                    campos_update["concluido_em"] = None

                atualizar_prazo(id_prazo, campos_update)
                st.session_state.aviso = "✅ Prazo atualizado!"
                st.session_state.modo_modal = None
                st.rerun()

        if cancelar:
            st.session_state.modo_modal = None
            st.rerun()

    # ===== MODO CONFIRMAÇÃO DE EXCLUSÃO =====
    if st.session_state.get("modo_modal") == "confirmar_excluir":
        st.divider()
        st.markdown("### ⚠️ Confirmar Exclusão")
        st.warning(f"Tem certeza que deseja excluir permanentemente o prazo **'{prazo['titulo']}'**? Esta ação não pode ser desfeita!")

        col_del1, col_del2 = st.columns(2)
        with col_del1:
            if st.button("🗑️ Sim, Excluir Definitivamente", use_container_width=True, type="primary", key=f"btn_confirmar_excl_{id_prazo}"):
                excluir_prazo(id_prazo)
                st.session_state.aviso = f"✅ Prazo '{prazo['titulo']}' excluído com sucesso!"
                st.session_state.modal_aberta = False
                st.rerun()

        with col_del2:
            if st.button("❌ Cancelar", use_container_width=True, key=f"btn_cancel_excl_{id_prazo}"):
                st.session_state.modo_modal = None
                st.rerun()


# ============================================
# FUNÇÕES DE BACKUP
# ============================================

@st.cache_data(ttl=300)
def carregar_backup_data():
    """Busca dados de todas as 3 tabelas para backup"""
    try:
        sb = supabase()

        # Busca os dados das 3 tabelas
        processos = sb.table(TABELA_PROCESSOS).select("*").execute().data or []
        prazos = sb.table(TABELA_PRAZOS).select("*").execute().data or []
        audiencias = sb.table(TABELA_AUDIENCIAS).select("*").execute().data or []

        return processos, prazos, audiencias
    except Exception as e:
        st.error(f"Erro ao carregar dados para backup: {e}")
        return [], [], []


def fazer_backup_completo():
    """Cria arquivo CSV combinado com dados de todas as tabelas"""
    try:
        processos, prazos, audiencias = carregar_backup_data()

        # Converte para DataFrames
        df_processos = pd.DataFrame(processos) if processos else pd.DataFrame()
        df_prazos = pd.DataFrame(prazos) if prazos else pd.DataFrame()
        df_audiencias = pd.DataFrame(audiencias) if audiencias else pd.DataFrame()

        # Adiciona uma coluna de tabela para identificar a origem dos dados
        if not df_processos.empty:
            df_processos.insert(0, '_tabela', 'PROCESSOS')
        if not df_prazos.empty:
            df_prazos.insert(0, '_tabela', 'PRAZOS')
        if not df_audiencias.empty:
            df_audiencias.insert(0, '_tabela', 'AUDIENCIAS')

        # Combina todos os dados em um único DataFrame
        dfs = [df_processos, df_prazos, df_audiencias]
        dfs = [df for df in dfs if not df.empty]

        if dfs:
            df_backup = pd.concat(dfs, axis=0, ignore_index=True, sort=False)
        else:
            df_backup = pd.DataFrame()

        # Converte para CSV
        if not df_backup.empty:
            csv_data = df_backup.to_csv(index=False, sep=';', encoding='utf-8-sig')
            return csv_data
        else:
            return "Nenhum dado para fazer backup"

    except Exception as e:
        st.error(f"Erro ao criar backup: {e}")
        return None


def fazer_backup_separado():
    """Cria 3 CSVs separados (um por tabela)"""
    try:
        processos, prazos, audiencias = carregar_backup_data()

        # Converte para DataFrames
        df_processos = pd.DataFrame(processos) if processos else pd.DataFrame()
        df_prazos = pd.DataFrame(prazos) if prazos else pd.DataFrame()
        df_audiencias = pd.DataFrame(audiencias) if audiencias else pd.DataFrame()

        # Cria CSVs separados
        csv_processos = df_processos.to_csv(index=False, sep=';', encoding='utf-8-sig') if not df_processos.empty else ""
        csv_prazos = df_prazos.to_csv(index=False, sep=';', encoding='utf-8-sig') if not df_prazos.empty else ""
        csv_audiencias = df_audiencias.to_csv(index=False, sep=';', encoding='utf-8-sig') if not df_audiencias.empty else ""

        # Combina os 3 em um único arquivo com separadores visuais
        backup_completo = f"""=== BACKUP COMPLETO - {dt.datetime.now(TZ).strftime('%d/%m/%Y %H:%M')} ===

--- TABELA: PROCESSOS ({len(df_processos)} registros) ---
{csv_processos}

--- TABELA: PRAZOS ({len(df_prazos)} registros) ---
{csv_prazos}

--- TABELA: AUDIÊNCIAS ({len(df_audiencias)} registros) ---
{csv_audiencias}
"""
        return backup_completo

    except Exception as e:
        st.error(f"Erro ao criar backup: {e}")
        return None



# ===== FUNÇÕES DE FILTRO AVANÇADO =====
def renderizar_filtros_sidebar(df_prazos, responsaveis, tipos, prioridades):
    """Renderiza os filtros avançados na sidebar."""
    with st.sidebar:
        st.markdown("---")
        st.subheader("🔍 Filtros Avançados")

        filtros = {}

        # Filtro por responsável
        filtros['responsaveis'] = st.multiselect(
            "👤 Responsável",
            options=responsaveis,
            default=responsaveis,
            key="filtro_resp"
        )

        # Filtro por status
        status_options = ["Ativo", "Concluído", "Arquivado"]
        filtros['status'] = st.multiselect(
            "📊 Status",
            options=status_options,
            default=["Ativo"],
            key="filtro_status"
        )

        # Filtro por tipo
        filtros['tipos'] = st.multiselect(
            "📋 Tipo",
            options=tipos,
            default=tipos,
            key="filtro_tipo"
        )

        # Filtro por prioridade
        filtros['prioridades'] = st.multiselect(
            "🔴 Prioridade",
            options=prioridades,
            default=prioridades,
            key="filtro_prior"
        )

        # Filtro por intervalo de datas
        col1, col2 = st.columns(2)
        with col1:
            filtros['data_inicio'] = st.date_input(
                "📅 Data Inicial",
                value=pd.Timestamp.now(tz="America/Sao_Paulo").date() - pd.Timedelta(days=30),
                key="filtro_data_inicio"
            )
        with col2:
            filtros['data_fim'] = st.date_input(
                "📅 Data Final",
                value=pd.Timestamp.now(tz="America/Sao_Paulo").date() + pd.Timedelta(days=90),
                key="filtro_data_fim"
            )

        # Filtro por texto (cliente, processo)
        filtros['texto'] = st.text_input(
            "🔎 Buscar (Cliente, Processo)",
            placeholder="Digite cliente ou número do processo...",
            key="filtro_texto"
        )

        st.markdown("---")

    return filtros


def aplicar_filtros(df_prazos, filtros):
    """Aplica os filtros ao DataFrame de prazos."""
    df = df_prazos.copy()

    # Converter data_fatal para datetime se não estiver
    if 'data_fatal' in df.columns:
        df['data_fatal'] = pd.to_datetime(df['data_fatal'], errors='coerce')

    # Filtro por responsável
    if filtros.get('responsaveis'):
        df = df[df['responsavel'].isin(filtros['responsaveis'])]

    # Filtro por status
    if filtros.get('status'):
        status_filter = []
        for s in filtros['status']:
            if s == "Ativo":
                status_filter.append(df[(~df['concluido']) & (~df['arquivado'])].index)
            elif s == "Concluído":
                status_filter.append(df[df['concluido']].index)
            elif s == "Arquivado":
                status_filter.append(df[df['arquivado']].index)
        if status_filter:
            indices_combinados = []
            for idx in status_filter:
                indices_combinados.extend(idx.tolist())
            df = df.loc[list(set(indices_combinados))]

    # Filtro por tipo
    if filtros.get('tipos'):
        df = df[df['tipo'].isin(filtros['tipos'])]

    # Filtro por prioridade
    if filtros.get('prioridades'):
        df = df[df['prioridade'].isin(filtros['prioridades'])]

    # Filtro por data
    if filtros.get('data_inicio') and 'data_fatal' in df.columns:
        try:
            data_inicio = pd.Timestamp(filtros['data_inicio'])
            df = df[df['data_fatal'].dt.date >= filtros['data_inicio']]
        except Exception:
            pass

    if filtros.get('data_fim') and 'data_fatal' in df.columns:
        try:
            data_fim = pd.Timestamp(filtros['data_fim'])
            df = df[df['data_fatal'].dt.date <= filtros['data_fim']]
        except Exception:
            pass

    # Filtro por texto
    if filtros.get('texto') and 'cliente' in df.columns:
        texto = filtros['texto'].lower()
        mask_cliente = df['cliente'].fillna('').str.lower().str.contains(texto, na=False)
        mask_processo = df['processo'].fillna('').str.lower().str.contains(texto, na=False)
        df = df[mask_cliente | mask_processo]

    return df


def exibir_resumo_filtros(df_original, df_filtrado):
    """Exibe resumo das buscas com métricas."""
    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total de Prazos",
        len(df_original),
        f"{len(df_original) - len(df_filtrado)} excluídos" if len(df_original) > 0 else ""
    )

    col2.metric(
        "Resultado da Busca",
        len(df_filtrado),
        f"{(len(df_filtrado) / len(df_original) * 100):.1f}%" if len(df_original) > 0 else "0%"
    )

    if len(df_original) > 0:
        percentual = (len(df_filtrado) / len(df_original) * 100)
        col3.metric("Percentual", f"{percentual:.1f}%")
    else:
        col3.metric("Percentual", "0%")



# =====================================================================
# 💰 FINANCEIRO: cobranças de clientes e baixas (pagamentos parciais ou integrais)
# Tabelas no Supabase: "financeiro" (cobranças) e "pagamentos" (baixas)
# =====================================================================
TABELA_FIN = "financeiro"
TABELA_PAG = "pagamentos"
TIPOS_COBRANCA = ["Honorários", "Custas", "Êxito", "Outro"]
FORMAS_PAGAMENTO = ["Pix", "Dinheiro", "Transferência", "Boleto", "Cartão", "Outra"]
STATUS_FIN = ["Todos", "Atrasada", "Parcial", "Em aberto", "Quitada", "Cancelada"]


@st.cache_data(ttl=60, show_spinner=False)
def carregar_financeiro():
    try:
        cob = supabase().table(TABELA_FIN).select("*").order("vencimento").execute().data or []
        pag = supabase().table(TABELA_PAG).select("*").order("data").execute().data or []
    except Exception:
        st.warning("Tabelas do financeiro não encontradas. Execute o SQL de criação no Supabase.")
        return pd.DataFrame(), pd.DataFrame()
    return pd.DataFrame(cob), pd.DataFrame(pag)


def _status_cobranca(r) -> str:
    if r["cancelada"]:
        return "Cancelada"
    if r["saldo"] <= 0.005:
        return "Quitada"
    if pd.notna(r["vencimento"]) and r["vencimento"] < hoje():
        return "Atrasada"
    if r["pago"] > 0:
        return "Parcial"
    return "Em aberto"


def calcular_financeiro(df_c: pd.DataFrame, df_p: pd.DataFrame) -> pd.DataFrame:
    """Junta cobranças com seus pagamentos e calcula pago, saldo e situação."""
    if df_c.empty:
        return pd.DataFrame()
    df = df_c.copy()
    df["vencimento"] = pd.to_datetime(df["vencimento"], errors="coerce").dt.date
    df["valor_total"] = pd.to_numeric(df["valor_total"], errors="coerce").fillna(0.0)
    df["cancelada"] = df["cancelada"].fillna(False).astype(bool)
    if df_p.empty:
        totais = {}
    else:
        p = df_p.copy()
        p["valor"] = pd.to_numeric(p["valor"], errors="coerce").fillna(0.0)
        totais = p.groupby("cobranca_id")["valor"].sum().to_dict()
    df["pago"] = df["id"].map(lambda i: float(totais.get(i, 0.0)))
    df["saldo"] = (df["valor_total"] - df["pago"]).clip(lower=0)
    df["situacao"] = df.apply(_status_cobranca, axis=1)
    return df


def inserir_cobranca(registro: dict) -> None:
    supabase().table(TABELA_FIN).insert(registro).execute()
    carregar_financeiro.clear()


def definir_cancelada(id_cobranca: int, cancelada: bool) -> None:
    supabase().table(TABELA_FIN).update({"cancelada": cancelada}).eq("id", id_cobranca).execute()
    carregar_financeiro.clear()


def atualizar_cobranca(id_cobranca: int, campos: dict) -> None:
    supabase().table(TABELA_FIN).update(campos).eq("id", id_cobranca).execute()
    carregar_financeiro.clear()


def excluir_cobrancas(ids: list) -> None:
    """Exclui cobranças (e, por cascata, os pagamentos delas)."""
    if not ids:
        return
    supabase().table(TABELA_FIN).delete().in_("id", [int(i) for i in ids]).execute()
    carregar_financeiro.clear()


def registrar_pagamento(id_cobranca: int, data: dt.date, valor: float, forma: str, obs: str) -> None:
    supabase().table(TABELA_PAG).insert({
        "cobranca_id": id_cobranca,
        "data": data.isoformat(),
        "valor": round(float(valor), 2),
        "forma": forma,
        "observacoes": obs or None,
    }).execute()
    carregar_financeiro.clear()


def excluir_pagamento(id_pagamento: int) -> None:
    supabase().table(TABELA_PAG).delete().eq("id", id_pagamento).execute()
    carregar_financeiro.clear()


def _somar_meses(d: dt.date, meses: int) -> dt.date:
    """Soma meses a uma data, ajustando para o último dia do mês quando preciso."""
    import calendar
    m = d.month - 1 + meses
    ano = d.year + m // 12
    mes = m % 12 + 1
    dia = min(d.day, calendar.monthrange(ano, mes)[1])
    return dt.date(ano, mes, dia)


def _reais(v) -> str:
    try:
        return f"R$ {float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return "R$ 0,00"


@st.dialog("🧮 Conferir parcelas", width="large")
def janela_parcelas() -> None:
    prev = st.session_state.get("fin_prev")
    meta = st.session_state.get("fin_prev_meta")
    if prev is None or not meta:
        st.info("Nada para mostrar. Preencha os dados e clique em Gerar parcelas.")
        return

    st.caption(f"**{meta['cliente']}** | total {_reais(meta['total'])} em {meta['n']} parcela(s). "
               "Escolha o valor e a data de cada uma.")
    ver = st.session_state.get("fin_prev_ver", 0)
    editado = st.data_editor(
        prev,
        key=f"fin_editor_{ver}",
        hide_index=True,
        use_container_width=True,
        num_rows="fixed",
        column_config={
            "Parcela": st.column_config.NumberColumn(disabled=True),
            "Valor": st.column_config.NumberColumn(format="R$ %.2f", min_value=0.01),
            "Vencimento": st.column_config.DateColumn(format="DD/MM/YYYY"),
        },
    )
    valores_ed = pd.to_numeric(editado["Valor"], errors="coerce")
    soma = round(float(valores_ed.fillna(0).sum()), 2)
    datas_ok = not editado["Vencimento"].isna().any()
    valores_ok = not valores_ed.isna().any() and not (valores_ed <= 0).any()
    diferenca = abs(soma - meta["total"]) > 0.005

    st.write(f"Soma das parcelas: **{_reais(soma)}** de {_reais(meta['total'])}")
    if diferenca:
        st.warning("⚠️ A soma não bate com o total. Ajuste antes de salvar.")
    if not datas_ok:
        st.warning("⚠️ Preencha a data de todas as parcelas.")

    col_salvar, col_cancelar = st.columns(2)
    with col_salvar:
        if st.button("💾 Salvar cobrança(s)", type="primary", use_container_width=True,
                     disabled=diferenca or not datas_ok or not valores_ok):
            try:
                registros = []
                grupo_id = uuid.uuid4().hex
                n = meta["n"]
                for _, linha in editado.iterrows():
                    i = int(linha["Parcela"])
                    if n == 1:
                        desc_i = meta["descricao"] or None
                    else:
                        desc_i = (f"{meta['descricao']} – " if meta["descricao"] else "") + f"Parcela {i}/{n}"
                    registros.append({
                        "cliente": meta["cliente"],
                        "processo": meta["processo"],
                        "tipo": meta["tipo"],
                        "descricao": desc_i,
                        "valor_total": round(float(linha["Valor"]), 2),
                        "vencimento": pd.to_datetime(linha["Vencimento"]).date().isoformat(),
                        "cancelada": False,
                        "observacoes": meta["observacoes"],
                        "grupo": grupo_id,
                    })
                supabase().table(TABELA_FIN).insert(registros).execute()
                carregar_financeiro.clear()
                st.session_state.pop("fin_prev", None)
                st.session_state.pop("fin_prev_meta", None)
                st.session_state.aviso = f"✅ {len(registros)} cobrança(s) cadastrada(s)!"
                st.rerun()
            except Exception as e:
                st.error(f"❌ Erro ao salvar: {e}")
    with col_cancelar:
        if st.button("❌ Cancelar", use_container_width=True):
            st.session_state.pop("fin_prev", None)
            st.session_state.pop("fin_prev_meta", None)
            st.rerun()


def tela_financeiro(df_processos: pd.DataFrame) -> None:
    st.header("💰 Financeiro")
    df_c, df_p = carregar_financeiro()
    df = calcular_financeiro(df_c, df_p)

    ativas = df[~df["cancelada"]] if not df.empty else df
    total_receber = float(ativas["saldo"].sum()) if not ativas.empty else 0.0
    vencido = float(ativas[ativas["situacao"] == "Atrasada"]["saldo"].sum()) if not ativas.empty else 0.0
    recebido_mes = 0.0
    if not df_p.empty:
        datas = pd.to_datetime(df_p["data"], errors="coerce")
        mes_atual = hoje()
        mascara = (datas.dt.year == mes_atual.year) & (datas.dt.month == mes_atual.month)
        recebido_mes = float(pd.to_numeric(df_p.loc[mascara, "valor"], errors="coerce").fillna(0).sum())
    clientes_devendo = int(ativas[ativas["saldo"] > 0]["cliente"].nunique()) if not ativas.empty else 0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("A receber", _reais(total_receber))
    m2.metric("Vencido", _reais(vencido))
    m3.metric("Recebido no mês", _reais(recebido_mes))
    m4.metric("Clientes devendo", clientes_devendo)

    tab_lista, tab_baixa, tab_novo = st.tabs(["📋 Cobranças", "💵 Dar baixa", "➕ Nova cobrança"])

    # ===== LISTA =====
    with tab_lista:
        if df.empty:
            st.info("Nenhuma cobrança cadastrada ainda. Use a aba ➕ Nova cobrança.")
        else:
            f1, f2 = st.columns([2, 1])
            with f1:
                busca_cli = st.text_input("Buscar cliente", key="fin_busca", placeholder="Ex: NEVA")
            with f2:
                filtro_sit = st.selectbox("Situação", STATUS_FIN, key="fin_sit")

            visao = df.copy()
            if busca_cli.strip():
                alvo = remover_acentos(busca_cli.strip())
                visao = visao[visao["cliente"].apply(remover_acentos).str.contains(alvo, na=False, regex=False)]
            if filtro_sit != "Todos":
                visao = visao[visao["situacao"] == filtro_sit]
            visao = visao.sort_values(["situacao", "vencimento"])

            tabela = pd.DataFrame({
                "Cliente": visao["cliente"],
                "Processo": visao["processo"].fillna("—"),
                "Tipo": visao["tipo"].fillna("—"),
                "Descrição": visao["descricao"].fillna("—"),
                "Vencimento": visao["vencimento"],
                "Valor": visao["valor_total"].astype(float),
                "Pago": visao["pago"].astype(float),
                "Saldo": visao["saldo"].astype(float),
                "Situação": visao["situacao"],
            })
            st.dataframe(
                tabela,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Valor": st.column_config.NumberColumn(format="R$ %.2f"),
                    "Pago": st.column_config.NumberColumn(format="R$ %.2f"),
                    "Saldo": st.column_config.NumberColumn(format="R$ %.2f"),
                },
            )
            if not tabela.empty:
                titulo_xls = "Financeiro - cobranças"
                caminho_xls = gerar_excel_processos_fase(tabela.fillna(""), titulo_xls, nome_aba="Financeiro")
                with open(caminho_xls, "rb") as arq:
                    st.download_button(
                        "📊 Baixar Excel", data=arq.read(),
                        file_name=f"financeiro_{hoje().isoformat()}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key="fin_xls",
                    )

        if not df.empty:
            st.divider()
            st.markdown("**✏️ Editar uma cobrança (valor, vencimento ou descrição)**")
            opc_edit = {
                f"{r['cliente']} | {r['descricao'] or r['tipo'] or 'Cobrança'} | vence {r['vencimento'] or '—'} | {_reais(r['valor_total'])}": r
                for _, r in df.sort_values(["cliente", "vencimento"]).iterrows()
            }
            esc_edit = st.selectbox("Escolha a cobrança", list(opc_edit.keys()), key="fin_edit_sel")
            ce = opc_edit[esc_edit]
            id_e = int(ce["id"])
            venc_atual = ce["vencimento"] if pd.notna(ce["vencimento"]) else hoje()
            with st.form(f"form_edit_cob_{id_e}"):
                e1, e2, e3 = st.columns(3)
                with e1:
                    ev_valor = st.number_input("Valor (R$)", min_value=0.0, value=float(ce["valor_total"]),
                                               step=10.0, format="%.2f", key=f"ev_{id_e}")
                with e2:
                    ev_venc = st.date_input("Vencimento", value=venc_atual, format="DD/MM/YYYY", key=f"evv_{id_e}")
                with e3:
                    ev_desc = st.text_input("Descrição", value=ce["descricao"] or "", key=f"evd_{id_e}")
                st.caption(f"Já pago: {_reais(ce['pago'])}. O valor não pode ficar abaixo disso.")
                if st.form_submit_button("💾 Salvar alterações", type="primary", use_container_width=True):
                    if ev_valor <= 0:
                        st.error("❌ Informe um valor maior que zero.")
                    elif ev_valor < float(ce["pago"]) - 0.005:
                        st.error(f"❌ O valor não pode ser menor que o já pago ({_reais(ce['pago'])}).")
                    else:
                        try:
                            atualizar_cobranca(id_e, {
                                "valor_total": round(float(ev_valor), 2),
                                "vencimento": ev_venc.isoformat(),
                                "descricao": ev_desc.strip() or None,
                            })
                            st.session_state.aviso = "✅ Cobrança atualizada!"
                            st.rerun()
                        except Exception as e:
                            st.error(f"❌ Erro ao atualizar: {e}")

            # ----- excluir a cobrança ou todas as parcelas do mesmo lançamento -----
            grupo_e = ce["grupo"] if "grupo" in df.columns and isinstance(ce.get("grupo"), str) else None
            ids_excluir = [int(x) for x in df[df["grupo"] == grupo_e]["id"]] if grupo_e else [id_e]
            pagos_excluir = float(df_p[df_p["cobranca_id"].isin(ids_excluir)]["valor"].sum()) if not df_p.empty else 0.0
            rotulo_del = (f"🗑️ Excluir TODAS as {len(ids_excluir)} parcelas deste lançamento" if len(ids_excluir) > 1
                          else "🗑️ Excluir esta cobrança")
            with st.expander("🗑️ Excluir"):
                st.warning("Exclusão permanente. Os pagamentos registrados nessas cobranças também serão apagados."
                           + (f" Já há {_reais(pagos_excluir)} em pagamentos." if pagos_excluir > 0 else ""))
                if st.checkbox("Entendo que é permanente e quero excluir", key=f"conf_del_{id_e}"):
                    if st.button(rotulo_del, type="primary", key=f"del_btn_{id_e}"):
                        try:
                            excluir_cobrancas(ids_excluir)
                            st.session_state.aviso = f"✅ {len(ids_excluir)} cobrança(s) excluída(s)."
                            st.rerun()
                        except Exception as e:
                            st.error(f"❌ Erro ao excluir: {e}")

    # ===== DAR BAIXA =====
    with tab_baixa:
        abertas = df[(~df["cancelada"]) & (df["saldo"] > 0.005)] if not df.empty else df
        if abertas.empty:
            st.success("✅ Nenhuma cobrança em aberto.")
        else:
            opcoes = {
                f"{r['cliente']} | {r['descricao'] or r['tipo'] or 'Cobrança'} | vence {r['vencimento'] or '—'} | saldo {_reais(r['saldo'])}": r
                for _, r in abertas.sort_values(["vencimento", "cliente"]).iterrows()
            }
            escolha = st.selectbox("Escolha a cobrança", list(opcoes.keys()), key="fin_escolha")
            cob = opcoes[escolha]
            id_cob = int(cob["id"])

            c1, c2, c3 = st.columns(3)
            c1.metric("Valor", _reais(cob["valor_total"]))
            c2.metric("Já pago", _reais(cob["pago"]))
            c3.metric("Saldo", _reais(cob["saldo"]))

            with st.form(f"form_baixa_{id_cob}", clear_on_submit=True):
                b1, b2 = st.columns(2)
                with b1:
                    data_pag = st.date_input("Data do pagamento", value=hoje(), format="DD/MM/YYYY")
                    valor_pag = st.number_input("Valor recebido (R$)", min_value=0.01, max_value=float(cob["saldo"]) if cob["saldo"] > 0 else 0.01,
                                                value=float(cob["saldo"]), step=10.0, format="%.2f")
                with b2:
                    forma = st.selectbox("Forma", FORMAS_PAGAMENTO, key=f"forma_{id_cob}")
                    obs_pag = st.text_input("Observação (opcional)", key=f"obs_pag_{id_cob}")
                if st.form_submit_button("💵 Registrar pagamento", type="primary", use_container_width=True):
                    try:
                        registrar_pagamento(id_cob, data_pag, valor_pag, forma, obs_pag)
                        st.session_state.aviso = "✅ Pagamento registrado!"
                        st.rerun()
                    except Exception as e:
                        st.error(f"❌ Erro ao registrar: {e}")

            st.markdown("**Pagamentos desta cobrança**")
            pags = df_p[df_p["cobranca_id"] == id_cob] if not df_p.empty else pd.DataFrame()
            if pags.empty:
                st.caption("Nenhum pagamento registrado ainda.")
            else:
                st.dataframe(pd.DataFrame({
                    "Data": pd.to_datetime(pags["data"], errors="coerce").dt.date,
                    "Valor": pd.to_numeric(pags["valor"], errors="coerce").astype(float),
                    "Forma": pags["forma"].fillna("—"),
                    "Observação": pags["observacoes"].fillna("—"),
                }), use_container_width=True, hide_index=True,
                    column_config={"Valor": st.column_config.NumberColumn(format="R$ %.2f")})
                with st.expander("↩️ Estornar um pagamento (desfazer baixa)"):
                    opc_pag = {
                        f"{pd.to_datetime(p['data']).strftime('%d/%m/%Y')} | {_reais(p['valor'])} | {p['forma'] or '—'}": int(p["id"])
                        for _, p in pags.iterrows()
                    }
                    pag_escolhido = st.selectbox("Pagamento", list(opc_pag.keys()), key=f"est_sel_{id_cob}")
                    if st.checkbox("Confirmo que quero estornar este pagamento", key=f"est_ok_{id_cob}"):
                        if st.button("↩️ Estornar", key=f"est_btn_{id_cob}"):
                            excluir_pagamento(opc_pag[pag_escolhido])
                            st.session_state.aviso = "✅ Pagamento estornado!"
                            st.rerun()

            st.divider()
            if st.button("🚫 Cancelar esta cobrança (ex.: lançada errado)", key=f"canc_{id_cob}"):
                definir_cancelada(id_cob, True)
                st.session_state.aviso = "✅ Cobrança cancelada."
                st.rerun()

    # ===== NOVA COBRANÇA (parcelas editáveis antes de salvar) =====
    with tab_novo:
        ativos_proc = df_processos[df_processos["ativo"]].drop_duplicates(subset=["numero"]).sort_values("numero") if not df_processos.empty else pd.DataFrame()
        mapa_proc = {"— sem processo —": (None, "")}
        for _, p in ativos_proc.iterrows():
            mapa_proc[f"{p['numero']} | {p['cliente']}"] = (p["numero"], p["cliente"])

        st.caption("Informe os dados, clique em **🧮 Gerar parcelas**, confira e ajuste valores e datas, e depois salve.")
        n1, n2 = st.columns(2)
        with n1:
            proc_escolhido = st.selectbox("Processo (opcional)", list(mapa_proc.keys()), key="fin_novo_proc")
            cliente_txt = st.text_input("Cliente *", help="Se escolher um processo acima, pode deixar em branco.", key="fin_novo_cli")
            tipo = st.selectbox("Tipo", TIPOS_COBRANCA, key="fin_novo_tipo")
            descricao = st.text_input("Descrição", placeholder="Ex: Honorários do processo", key="fin_novo_desc")
        with n2:
            valor_novo = st.number_input("Valor total (R$) *", min_value=0.0, step=50.0, format="%.2f",
                                         key="fin_novo_valor", help="Se for parcelar, informe o valor TOTAL.")
            n_parcelas = st.number_input("Número de parcelas", min_value=1, max_value=120, value=1, step=1,
                                         key="fin_novo_n", help="1 = cobrança única.")
            venc_novo = st.date_input("Vencimento (1ª parcela)", value=hoje(), format="DD/MM/YYYY", key="fin_novo_venc")
        obs_novo = st.text_area("Observações", height=80, key="fin_novo_obs")

        if st.button("🧮 Gerar parcelas", use_container_width=True, key="fin_gerar"):
            total = round(float(valor_novo), 2)
            n = int(n_parcelas)
            cliente_final = (cliente_txt or mapa_proc[proc_escolhido][1] or "").strip()
            if not cliente_final:
                st.error("❌ Informe o cliente.")
            elif total <= 0:
                st.error("❌ Informe o valor da cobrança.")
            else:
                base = round(total / n, 2)
                valores = [base] * (n - 1) + [round(total - base * (n - 1), 2)]
                st.session_state["fin_prev"] = pd.DataFrame({
                    "Parcela": list(range(1, n + 1)),
                    "Valor": valores,
                    "Vencimento": [_somar_meses(venc_novo, i) for i in range(n)],
                })
                st.session_state["fin_prev_meta"] = {
                    "cliente": cliente_final,
                    "processo": mapa_proc[proc_escolhido][0],
                    "tipo": tipo,
                    "descricao": descricao.strip(),
                    "observacoes": obs_novo.strip() or None,
                    "total": total,
                    "n": n,
                }
                st.session_state["fin_prev_ver"] = st.session_state.get("fin_prev_ver", 0) + 1
                janela_parcelas()



def main() -> None:
    init_estado()
    aplicar_tema(carregar_tema())
    if not acesso_liberado():
        st.stop()

    try:
        df_prazos = carregar_prazos()
        df_processos = carregar_processos()
        df_audiencias = carregar_audiencias()
        df_pericias = carregar_pericias()
        df_defesas = carregar_defesas()
    except Exception as exc:
        st.error(f"Erro: {exc}")
        st.stop()

    with st.sidebar:
        if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png")):
            st.image(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png"), use_container_width=True)
        st.title("⚖️ Controladoria")
        # ===== CADASTROS: abrem em janela no centro da tela =====
        st.caption("➕ CADASTRAR")
        acoes_cadastro = {
            "📋 Novo Prazo": "novo_prazo",
            "⚖️ Novo Processo": "novo_processo",
            "📝 Colar Despacho": "despacho",
            "📅 Nova Audiência": "nova_audiencia",
            "🔬 Nova Perícia": "nova_pericia",
            "🛡️ Nova Defesa": "nova_defesa",
            "📌 Demanda Administrativa": "demanda_admin",
        }
        for rotulo, janela in acoes_cadastro.items():
            st.button(
                rotulo,
                key=f"acao_{janela}",
                use_container_width=True,
                on_click=abrir_janela,
                args=(janela,),
            )

        st.caption("🧭 NAVEGAR")
        opcoes_menu = ["🏠 Início", "🎴 Cards", "📊 Relatórios", "💰 Financeiro"]

        # Garante que um valor antigo não quebre o menu
        if st.session_state.aba_selecionada not in opcoes_menu:
            st.session_state.aba_selecionada = opcoes_menu[0]

        # ===== MENU TOUCH-FRIENDLY: um botão de largura total por opção =====
        for opcao in opcoes_menu:
            st.button(
                opcao,
                key=f"menu_{opcao}",
                use_container_width=True,
                type="primary" if opcao == st.session_state.aba_selecionada else "secondary",
                on_click=selecionar_menu,
                args=(opcao,),
            )

        aba = st.session_state.aba_selecionada

        # ===== PESQUISA DE PROCESSOS: abre em janela no centro da tela =====
        st.button(
            "🗂️ Processos Cadastrados",
            key="acao_processos",
            use_container_width=True,
            on_click=abrir_janela,
            args=("processos",),
        )
        st.divider()

        if st.button("🔄 Recarregar Dados", use_container_width=True):
            carregar_prazos.clear()
            carregar_processos.clear()
            carregar_audiencias.clear()
            carregar_tema.clear()
            st.rerun()

        # ===== CONFIGURAÇÕES DO SISTEMA =====
        with st.expander("⚙️ Configurações do Sistema"):
            painel_aparencia()

            st.divider()

            # ===== DIAGNÓSTICO =====
            st.caption("🔧 DIAGNÓSTICO")
            if st.button("🔍 Diagnosticar Coluna 'Concluido Em'", use_container_width=True, key="diag_coluna_concluido"):
                with st.spinner("⏳ Executando diagnóstico..."):
                    resultado = diagnosticar_coluna_supabase()

                st.info("✅ Diagnóstico concluído! Verifique os logs acima.")

                with st.expander("📋 Resultado do Diagnóstico", expanded=True):
                    st.json(resultado)

            st.divider()

            st.caption("💾 BACKUP")

            col_backup1, col_backup2 = st.columns(2)

            with col_backup1:
                if st.button("📥 Backup Completo", use_container_width=True, key="backup_completo_sidebar"):
                    backup_data = fazer_backup_completo()
                    if backup_data:
                        timestamp = dt.datetime.now(TZ).strftime("%Y%m%d_%H%M%S")
                        nome_arquivo = f"backup_completo_{timestamp}.csv"
                        st.download_button(
                            label="⬇️ Baixar CSV",
                            data=backup_data,
                            file_name=nome_arquivo,
                            mime="text/csv",
                            use_container_width=True,
                        )

            with col_backup2:
                if st.button("📋 Backup Detalhado", use_container_width=True, key="backup_detalhado_sidebar"):
                    backup_data = fazer_backup_separado()
                    if backup_data:
                        timestamp = dt.datetime.now(TZ).strftime("%Y%m%d_%H%M%S")
                        nome_arquivo = f"backup_detalhado_{timestamp}.txt"
                        st.download_button(
                            label="⬇️ Baixar TXT",
                            data=backup_data,
                            file_name=nome_arquivo,
                            mime="text/plain",
                            use_container_width=True,
                        )

        st.divider()

        # Busca por cliente removida da barra lateral (use 🗂️ Processos Cadastrados)
        cliente_busca = ""

        if aba == "🏠 Início":
            # Tela principal com as abas (Ativos, Concluídos, Pauta...)
            pass
        elif aba == "🎴 Cards":
            # PASSO 2: Visão Cards Hierárquica (sem filtro global, mostra tudo por cliente)
            pass  # Renderizado no main area abaixo
        elif aba == "📊 Relatórios":
            # PASSO 2.5: Dashboard de Relatórios (renderizado no main area abaixo)
            pass

    st.title("⚖️ Controladoria Jurídica")
    st.caption(f"Hoje: {hoje():%d/%m/%Y}")

    # ===== JANELAS DE CADASTRO (modal no centro da tela) =====
    janela = st.session_state.pop("janela_aberta", None)
    if janela == "novo_prazo":
        janela_novo_prazo(df_processos)
    elif janela == "nova_audiencia":
        janela_nova_audiencia(df_processos)
    elif janela == "nova_pericia":
        janela_nova_pericia(df_processos)
    elif janela == "nova_defesa":
        janela_nova_defesa(df_processos)
    elif janela == "demanda_admin":
        janela_demanda_admin()
    elif janela == "novo_processo":
        janela_novo_processo()
    elif janela == "despacho":
        janela_despacho(df_processos)
    elif janela == "processos":
        janela_processos(df_processos, df_prazos)

    # ===== VERIFICAR SE PRECISA ABRIR MODAL DO CLIENTE =====
    if st.session_state.get("modal_cliente"):
        cliente_modal = st.session_state.pop("modal_cliente")
        modal_ficha_cliente(cliente_modal, df_prazos, df_processos, df_audiencias)

    # ===== VERIFICAR SE PRECISA ABRIR JANELA DE EDITAR (após modal fechar) =====
    if st.session_state.get("editar_prazo_id"):
        id_editar = st.session_state.pop("editar_prazo_id")
        janela_editar_prazo(id_editar, df_prazos, df_processos)

    # ===== ABRIR O PRAZO DIRETO (após clique na tabela) =====
    if st.session_state.get("abrir_prazo_id"):
        id_para_abrir = st.session_state.pop("abrir_prazo_id")
        janela_ver_prazo(id_para_abrir, df_prazos, df_processos)

    if st.session_state.aviso:
        st.toast(st.session_state.aviso)
        st.session_state.aviso = None

    # ===== PASSO 2: RENDERIZAR VISÃO CARDS HIERÁRQUICA =====
    if aba == "🎴 Cards":
        dashboard_cards_hierarquico(df_prazos, df_audiencias, df_processos)
        st.stop()

    # ===== PASSO 2.5: RENDERIZAR DASHBOARD DE RELATÓRIOS =====
    if aba == "📊 Relatórios":
        relatórios_dashboard(df_prazos, df_processos, df_audiencias, df_pericias, df_defesas)
        st.stop()

    # ===== FINANCEIRO (não depende de prazos) =====
    if aba == "💰 Financeiro":
        tela_financeiro(df_processos)
        st.stop()

    # ===== APLICAR FILTRO DE BUSCA NAS TABS =====
    df_prazos_filtrados, df_audiencias_filtradas = buscar_por_cliente(
        df_prazos, df_audiencias, cliente_busca
    )

    if cliente_busca:
        st.info(f"🔎 Filtrando por: **{cliente_busca}**")
        if df_prazos_filtrados.empty:
            st.warning("Nenhum prazo encontrado para este cliente.")
            st.stop()
    elif df_prazos.empty:
        st.info("Nenhum prazo.")
        st.stop()

    df_prazos = enriquecer(df_prazos_filtrados) if not df_prazos_filtrados.empty else pd.DataFrame()

    tab1, tab2, tab4, tab5, tab_def, tab6, tab_filtros = st.tabs(["📋 Ativos", "✅ Concluídos", "📦 Arquivo", "🔬 Perícias", "🛡️ Defesas", "📅 Audiências", "🔍 Filtros Avançados"])

    with tab1:
        # ===== PASSO 1: CARDS COM CORES DINÂMICAS =====
        st.write("**Filtrar por responsável:**")
        filtro_tab1 = st.selectbox(
            "Selecione",
            ["Todos"] + RESPONSAVEIS,
            key="filtro_ativos",
            label_visibility="collapsed"
        )

        prazos_ativos = df_prazos[~df_prazos["concluido"] & ~df_prazos["arquivado"]]


        # Aplicar filtro de responsável se não for "Todos"
        if filtro_tab1 != "Todos":
            prazos_ativos = prazos_ativos[prazos_ativos["responsavel"] == filtro_tab1]

        # ===== RENDERIZAR CARDS EM VEZ DE TABELA =====
        renderizar_cards_prazos(prazos_ativos, df_processos)

    with tab2:
        # ===== PASSO 5: FILTRO NA TAB 2 =====
        st.subheader("📋 Relatório de Prazos")

        prazos_concluidos = df_prazos[df_prazos["concluido"]]
        prazos_arquivados = df_prazos[df_prazos["arquivado"]]

        col1, col2, col3 = st.columns(3)
        col1.metric("✅ Concluídos", len(prazos_concluidos))
        col2.metric("📦 Arquivados", len(prazos_arquivados))
        col3.metric("🟢 Total", len(df_prazos))

        st.divider()
        st.markdown("**Prazos Concluídos:**")

        # Filtro para concluídos
        st.write("**Filtrar por responsável:**")
        filtro_tab2 = st.selectbox(
            "Selecione",
            ["Todos"] + RESPONSAVEIS,
            key="filtro_concluidos",
            label_visibility="collapsed"
        )

        if prazos_concluidos.empty:
            st.info("Nenhum prazo concluído ainda.")
        else:
            tabela_status(prazos_concluidos, df_processos, prefix="tab_concluidos", filtro_responsavel=filtro_tab2)

            st.divider()
            st.subheader("🔄 Reativar Prazo")

            col1, col2 = st.columns([2, 1])
            id_reativar = col1.selectbox(
                "Selecione um prazo concluído para reativar:",
                options=prazos_concluidos["id"].values,
                format_func=lambda x: f"{prazos_concluidos[prazos_concluidos['id'] == x]['cliente'].values[0]} | {prazos_concluidos[prazos_concluidos['id'] == x]['titulo'].values[0]} | {prazos_concluidos[prazos_concluidos['id'] == x]['data_fatal'].values[0].strftime('%d/%m/%Y')}",
                key="sel_reativar"
            )

            if col2.button("🔄 Reativar", use_container_width=True, type="secondary"):
                atualizar_campos({id_reativar: {"concluido": False, "concluido_em": None}})
                st.session_state.aviso = "✅ Prazo reativado!"
                st.session_state.editor_v += 1
                st.rerun()

    with tab4:
        prazos_arquivados = df_prazos[df_prazos["arquivado"]]
        if prazos_arquivados.empty:
            st.info("Nenhum prazo arquivado.")
        else:
            st.subheader("📦 Prazos Arquivados")
            tabela_status(prazos_arquivados, df_processos, prefix="tab_arquivados")

    with tab5:
        st.subheader("🔬 Perícias Cadastradas")

        if df_pericias.empty:
            st.info("Nenhuma perícia cadastrada.")
        else:
            # Separar por status
            pericias_requisitadas = df_pericias[df_pericias["status"] == "Requisitada"].sort_values("data_prazo")
            pericias_andamento = df_pericias[df_pericias["status"] == "Em andamento"].sort_values("data_prazo")
            pericias_concluidas = df_pericias[df_pericias["status"] == "Concluída"].sort_values("data_prazo", ascending=False)
            pericias_canceladas = df_pericias[df_pericias["status"] == "Cancelada"].sort_values("data_prazo", ascending=False)
            pericias_adiadas = df_pericias[df_pericias["status"] == "Adiada"].sort_values("data_prazo")

            col1, col2, col3, col4, col5 = st.columns(5)
            col1.metric("📌 Requisitadas", len(pericias_requisitadas))
            col2.metric("⚙️ Em andamento", len(pericias_andamento))
            col3.metric("✅ Concluídas", len(pericias_concluidas))
            col4.metric("❌ Canceladas", len(pericias_canceladas))
            col5.metric("⏸️ Adiadas", len(pericias_adiadas))

            st.divider()

            per_tab1, per_tab2, per_tab3, per_tab4, per_tab5 = st.tabs([
                f"📌 Requisitadas ({len(pericias_requisitadas)})",
                f"⚙️ Em andamento ({len(pericias_andamento)})",
                f"✅ Concluídas ({len(pericias_concluidas)})",
                f"❌ Canceladas ({len(pericias_canceladas)})",
                f"⏸️ Adiadas ({len(pericias_adiadas)})"
            ])

            with per_tab1:
                if pericias_requisitadas.empty:
                    st.info("Nenhuma perícia requisitada.")
                else:
                    for _, per in pericias_requisitadas.iterrows():
                        with st.container(border=True):
                            col1, col2 = st.columns([3, 1])
                            col1.markdown(f"**{per['processo']}** — {per['cliente']}")
                            col2.markdown(f"🔬 {per['tipo_pericia']}")
                            st.caption(f"📋 Laudo: {per['descricao_laudo'] if per['descricao_laudo'] else 'Sem descrição'}")
                            st.caption(f"👤 Perito: {per['perito_responsavel']} | 📅 Prazo: {per['data_prazo'].strftime('%d/%m/%Y')}")
                            st.caption(f"Responsável: {per['responsavel']} | 📝 {per['observacoes'] if per['observacoes'] else 'Sem observações'}")

            with per_tab2:
                if pericias_andamento.empty:
                    st.info("Nenhuma perícia em andamento.")
                else:
                    for _, per in pericias_andamento.iterrows():
                        with st.container(border=True):
                            col1, col2 = st.columns([3, 1])
                            col1.markdown(f"**{per['processo']}** — {per['cliente']}")
                            col2.markdown(f"🔬 {per['tipo_pericia']}")
                            st.caption(f"📋 Laudo: {per['descricao_laudo'] if per['descricao_laudo'] else 'Sem descrição'}")
                            st.caption(f"👤 Perito: {per['perito_responsavel']} | 📅 Prazo: {per['data_prazo'].strftime('%d/%m/%Y')}")
                            st.caption(f"Responsável: {per['responsavel']} | 📝 {per['observacoes'] if per['observacoes'] else 'Sem observações'}")

            with per_tab3:
                if pericias_concluidas.empty:
                    st.info("Nenhuma perícia concluída.")
                else:
                    for _, per in pericias_concluidas.iterrows():
                        with st.container(border=True):
                            col1, col2 = st.columns([3, 1])
                            col1.markdown(f"**{per['processo']}** — {per['cliente']}")
                            col2.markdown(f"✅ {per['tipo_pericia']}")
                            st.caption(f"📋 Laudo: {per['descricao_laudo'] if per['descricao_laudo'] else 'Sem descrição'}")
                            st.caption(f"👤 Perito: {per['perito_responsavel']} | 📅 Concluída: {per['data_conclusao'].strftime('%d/%m/%Y') if per['data_conclusao'] else 'Sem data'}")
                            st.caption(f"Responsável: {per['responsavel']} | 📝 {per['observacoes'] if per['observacoes'] else 'Sem observações'}")

            with per_tab4:
                if pericias_canceladas.empty:
                    st.info("Nenhuma perícia cancelada.")
                else:
                    for _, per in pericias_canceladas.iterrows():
                        with st.container(border=True):
                            col1, col2 = st.columns([3, 1])
                            col1.markdown(f"**{per['processo']}** — {per['cliente']}")
                            col2.markdown(f"❌ {per['tipo_pericia']}")
                            st.caption(f"📋 Laudo: {per['descricao_laudo'] if per['descricao_laudo'] else 'Sem descrição'}")
                            st.caption(f"👤 Perito: {per['perito_responsavel']} | 📅 Prazo era: {per['data_prazo'].strftime('%d/%m/%Y')}")
                            st.caption(f"Responsável: {per['responsavel']} | 📝 {per['observacoes'] if per['observacoes'] else 'Sem observações'}")

            with per_tab5:
                if pericias_adiadas.empty:
                    st.info("Nenhuma perícia adiada.")
                else:
                    for _, per in pericias_adiadas.iterrows():
                        with st.container(border=True):
                            col1, col2 = st.columns([3, 1])
                            col1.markdown(f"**{per['processo']}** — {per['cliente']}")
                            col2.markdown(f"⏸️ {per['tipo_pericia']}")
                            st.caption(f"📋 Laudo: {per['descricao_laudo'] if per['descricao_laudo'] else 'Sem descrição'}")
                            st.caption(f"👤 Perito: {per['perito_responsavel']} | 📅 Novo prazo: {per['data_prazo'].strftime('%d/%m/%Y')}")
                            st.caption(f"Responsável: {per['responsavel']} | 📝 {per['observacoes'] if per['observacoes'] else 'Sem observações'}")

    with tab_def:
        st.subheader("🛡️ Defesas")

        def _fmt_def(d):
            return d.strftime("%d/%m/%Y") if d is not None and pd.notna(d) else "—"

        if df_defesas.empty:
            st.info("Nenhuma defesa cadastrada. Use o botão 🛡️ Nova Defesa na barra lateral.")
        else:
            defesas_a_fazer = df_defesas[df_defesas["status"] == "A fazer"].sort_values("data_prazo", na_position="last")
            defesas_protocoladas = df_defesas[df_defesas["status"] == "Protocolada"].sort_values("data_protocolo", ascending=False, na_position="last")

            c1, c2 = st.columns(2)
            c1.metric("📌 A fazer", len(defesas_a_fazer))
            c2.metric("✅ Protocoladas", len(defesas_protocoladas))

            sub_a, sub_p = st.tabs([f"📌 A fazer ({len(defesas_a_fazer)})", f"✅ Protocoladas ({len(defesas_protocoladas)})"])

            with sub_a:
                if defesas_a_fazer.empty:
                    st.info("Nenhuma defesa a fazer.")
                for _, d in defesas_a_fazer.iterrows():
                    with st.container(border=True):
                        col1, col2, col3 = st.columns([3, 2, 2])
                        col1.markdown(f"**{d['cliente']}**  \n`{d['processo']}` · {d['tipo_defesa']}")
                        col2.markdown(f"📅 Prazo: **{_fmt_def(d['data_prazo'])}**")
                        col3.markdown(f"👤 {d['responsavel']}")
                        if d["descricao"]:
                            st.caption(d["descricao"])
                        with st.expander("✅ Marcar como protocolada"):
                            data_prot = st.date_input(
                                "Data do protocolo",
                                value=hoje(),
                                format="DD/MM/YYYY",
                                key=f"def_prot_data_{d['id']}",
                            )
                            if st.button("💾 Confirmar protocolo", type="primary", key=f"def_prot_ok_{d['id']}"):
                                atualizar_defesa(int(d["id"]), {"status": "Protocolada", "data_protocolo": data_prot.isoformat()})
                                st.session_state.aviso = f"✅ Defesa de {d['cliente']} protocolada em {data_prot.strftime('%d/%m/%Y')}!"
                                st.rerun()
                        editar_defesa_form(d)

            with sub_p:
                if defesas_protocoladas.empty:
                    st.info("Nenhuma defesa protocolada.")
                for _, d in defesas_protocoladas.iterrows():
                    with st.container(border=True):
                        col1, col2, col3 = st.columns([3, 2, 2])
                        col1.markdown(f"**{d['cliente']}**  \n`{d['processo']}` · {d['tipo_defesa']}")
                        col2.markdown(f"✅ Protocolada em: **{_fmt_def(d['data_protocolo'])}**")
                        col3.markdown(f"👤 {d['responsavel']} · prazo {_fmt_def(d['data_prazo'])}")
                        editar_defesa_form(d)

    with tab6:
        st.subheader("📅 Audiências Agendadas")

        if df_audiencias.empty:
            st.info("Nenhuma audiência agendada.")
        else:
            audiencias_agendadas = df_audiencias[df_audiencias["status"] == "Agendada"].sort_values("data_audiencia")
            audiencias_realizadas = df_audiencias[df_audiencias["status"] == "Realizada"].sort_values("data_audiencia", ascending=False)
            # "Cancelada" é o status antigo: continua aparecendo em Adiadas
            audiencias_adiadas = df_audiencias[df_audiencias["status"].isin(["Adiada", "Cancelada"])].sort_values("data_audiencia")

            col1, col2, col3 = st.columns(3)
            col1.metric("📅 Agendadas", len(audiencias_agendadas))
            col2.metric("✅ Realizadas", len(audiencias_realizadas))
            col3.metric("⏸️ Adiadas", len(audiencias_adiadas))

            st.divider()

            aud_tab1, aud_tab2, aud_tab3 = st.tabs([
                f"📅 Agendadas ({len(audiencias_agendadas)})",
                f"✅ Realizadas ({len(audiencias_realizadas)})",
                f"⏸️ Adiadas ({len(audiencias_adiadas)})"
            ])

            with aud_tab1:
                if audiencias_agendadas.empty:
                    st.info("✅ Nenhuma audiência agendada!")
                else:
                    tabela_audiencias(audiencias_agendadas, prefix="tab_agendadas")

            with aud_tab2:
                if audiencias_realizadas.empty:
                    st.info("Nenhuma audiência realizada ainda.")
                else:
                    tabela_audiencias(audiencias_realizadas, prefix="tab_realizadas")

            with aud_tab3:
                if audiencias_adiadas.empty:
                    st.info("Nenhuma audiência adiada.")
                else:
                    tabela_audiencias(audiencias_adiadas, prefix="tab_adiadas")

            st.divider()
            st.subheader("📥 Exportar Audiências")

            excel_path = gerar_audiencias_excel(df_audiencias)

            if excel_path:
                with open(excel_path, "rb") as f:
                    st.download_button(
                        label="📊 Baixar Audiências em Excel",
                        data=f.read(),
                        file_name=f"audiencias_{hoje().strftime('%d_%m_%Y')}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True
                    )


    with tab_filtros:
        st.subheader("🔍 Filtros Avançados para Prazos")
        st.divider()
        if df_prazos.empty:
            st.info("Nenhum prazo para filtrar.")
        else:
            filtros = renderizar_filtros_sidebar(df_prazos, RESPONSAVEIS, TIPOS, PRIORIDADES)
            st.divider()
            df_filtrado = aplicar_filtros(df_prazos, filtros)
            exibir_resumo_filtros(df_prazos, df_filtrado)
            st.divider()
            if not df_filtrado.empty:
                st.subheader("📋 Resultados")
                tabela_status(df_filtrado, df_processos, prefix="tab_filtros_avancados")
            else:
                st.info("Nenhum resultado com os filtros selecionados.")

    # ===== MODAL COM DETALHES COMPLETOS (APÓS TODAS AS ABAS) =====
    if st.session_state.get("modal_aberta") and st.session_state.get("id_modal"):
        id_prazo = st.session_state.id_modal
        prazo = df_prazos[df_prazos["id"] == id_prazo]

        if not prazo.empty:
            prazo = prazo.iloc[0]
            modal_detalhes_prazo(prazo, id_prazo, df_prazos, df_processos)

if __name__ == "__main__":
    main()
