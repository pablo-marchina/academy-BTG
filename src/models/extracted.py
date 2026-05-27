from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ProspectoExtraido(BaseModel):
    emissor: str = Field("", description="Nome do emissor / companhia")
    produto: str = Field("", description="Tipo do produto: debenture, cri, cra, cdb, lci, lca, fii, fip")
    indexador: str = Field("", description="Indexador: CDI, IPCA, PRE, SELIC, IGPM")
    taxa: Optional[float] = Field(None, description="Taxa da oferta em percentual (ex: 1.35 para CDI+1.35%)")
    taxa_raw: str = Field("", description="Taxa no formato original do prospecto")
    spread_bps: Optional[int] = Field(None, description="Spread em basis points sobre o indexador")
    vencimento: Optional[str] = Field(None, description="Data de vencimento (AAAA-MM-DD)")
    prazo_meses: Optional[int] = Field(None, description="Prazo em meses")
    rating: Optional[str] = Field(None, description="Rating do emissor/oferta (ex: AAA, AA+, A-)")
    lastro: str = Field("", description="Lastro declarado no documento")
    rating_agencia: Optional[str] = Field(None, description="Agência de rating: S&P, Moody's, Fitch, etc.")
    garantias: str = Field("", description="Tipo de garantia: real, fidejussória, pessoal, flutuante, etc.")
    covenants: List[str] = Field(default_factory=list, description="Covenants financeiros e não-financeiros")
    coordenador: Optional[str] = Field(None, description="Coordenador líder da emissão")
    coordenadores: List[str] = Field(default_factory=list, description="Todos os coordenadores")
    ticker: Optional[str] = Field(None, description="Código de negociação observado em documento oficial")
    isin: Optional[str] = Field(None, description="Código ISIN da oferta")
    volume_total: Optional[float] = Field(None, description="Volume total da emissão em reais")
    volume_info: str = Field("", description="Volume no formato original do prospecto")
    valor_total: Optional[float] = Field(None, description="Valor total observado em reais")
    valor_nominal: Optional[float] = Field(None, description="Valor nominal unitario observado")
    valor_unitario: Optional[float] = Field(None, description="Valor unitário de cada título")
    quantidade_ofertada: Optional[int] = Field(None, description="Quantidade de títulos ofertados")
    quantidade_total: Optional[float] = Field(None, description="Quantidade total de ativos ou cotas")
    isento_ir: bool = Field(False, description="Se é isento de IR (LCA, LCI, CRA, CRI)")
    remuneracao: str = Field("", description="Descrição completa da remuneração")
    cronograma: str = Field("", description="Cronograma de eventos da oferta")
    inicio_reserva: Optional[str] = Field(None, description="Data de inicio de reserva")
    fim_reserva: Optional[str] = Field(None, description="Data de fim de reserva")
    liquidacao: Optional[str] = Field(None, description="Data de liquidacao")
    data_emissao: Optional[str] = Field(None, description="Data de emissão")
    data_registro: Optional[str] = Field(None, description="Data de registro na CVM/ANBIMA")
    tipo_oferta: str = Field("", description="Tipo: pública, privada, esforços restritos, etc.")
    publico_alvo: str = Field("", description="Público-alvo declarado no documento")
    preco_oferta: Optional[float] = Field(None, description="Preço ou valor da cota/título na oferta")
    patrimonio_liquido: Optional[float] = Field(None, description="Patrimonio liquido observado")
    numero_cotas: Optional[float] = Field(None, description="Numero de cotas observado")
    valor_patrimonial_por_cota: Optional[float] = Field(None, description="Valor patrimonial por cota observado")
    administrador: Optional[str] = Field(None, description="Administrador do fundo, quando aplicável")
    gestor: Optional[str] = Field(None, description="Gestor do fundo, quando aplicável")
    custodiante: Optional[str] = Field(None, description="Custodiante, quando informado")
    escriturador: Optional[str] = Field(None, description="Escriturador, quando informado")
    destinacao_recursos: str = Field("", description="Destinacao dos recursos declarada")
    subordinacao: str = Field("", description="Subordinacao ou estrutura de classes")
    esforcos_restritos: bool = Field(False, description="Se é oferta com esforços restritos (Res. 160)")
    confidence_score: float = Field(0.0, description="Confiança da extração (0-1)")
    erros: List[str] = Field(default_factory=list, description="Problemas encontrados na extração")


class ExtracaoResult(BaseModel):
    documento_id: str = ""
    caminho_pdf: str = ""
    documento_tipo: str = ""
    paginas_total: int = 0
    paginas_extraidas: int = 0
    paginas_relevantes: List[int] = Field(default_factory=list)
    texto_amostra: str = ""
    tamanho_texto: int = 0
    extraido: ProspectoExtraido = Field(default_factory=ProspectoExtraido)
    evidencias: Dict[str, Any] = Field(default_factory=dict)
    sucesso: bool = False
