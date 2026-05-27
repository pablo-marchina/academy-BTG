export interface FonteInfo {
  nome: string;
  url: string;
  descricao: string;
}

export const FONTES_CATALOGO: Record<string, FonteInfo> = {
  "bcb_sgs": {
    nome: "BCB SGS",
    url: "https://api.bcb.gov.br/dados/serie",
    descricao: "Séries temporais do Banco Central do Brasil (SELIC, CDI, IPCA, câmbio)",
  },
  "bcb_olinda": {
    nome: "BCB Olinda (Focus)",
    url: "https://olinda.bcb.gov.br/olinda/servico/Expectativas",
    descricao: "Expectativas de mercado Focus (SELIC, IPCA)",
  },
  "cvm_r160": {
    nome: "CVM Resolução 160",
    url: "https://dados.cvm.gov.br/dados/OFERTA/DISTRIB/DADOS/",
    descricao: "Ofertas públicas registradas na CVM",
  },
  "cvm_ipe": {
    nome: "CVM IPE",
    url: "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/",
    descricao: "Informações Periódicas e Eventuais (Fatos Relevantes)",
  },
  "cvm_sre": {
    nome: "CVM SRE",
    url: "https://web.cvm.gov.br/sre-publico-cvm/",
    descricao: "Sistema de Registro de Emissões da CVM",
  },
  "cvm_informe_fii": {
    nome: "CVM Informe Mensal FII",
    url: "https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/",
    descricao: "Informe mensal estruturado de Fundos Imobiliários",
  },
  "anbima": {
    nome: "ANBIMA Data",
    url: "https://data.anbima.com.br/api",
    descricao: "Dados padronizados ANBIMA (debêntures, CRI, CRA, FII)",
  },
  "anbima_secundario": {
    nome: "ANBIMA Secundário",
    url: "https://data.anbima.com.br/api/cri/taxas-indicativas",
    descricao: "Taxas indicativas de mercado secundário ANBIMA",
  },
  "brapi": {
    nome: "BRAPI",
    url: "https://brapi.dev/api",
    descricao: "Cotações de ações e indicadores do mercado brasileiro",
  },
  "brasilapi": {
    nome: "BrasilAPI",
    url: "https://brasilapi.com.br/api/cnpj",
    descricao: "Dados cadastrais de CNPJ e CNAE",
  },
  "tesouro": {
    nome: "Tesouro Transparente",
    url: "https://www.tesourotransparente.gov.br/",
    descricao: "Curva de títulos públicos (LTN, NTN-F, NTN-B, LFT)",
  },
  "fundamentus": {
    nome: "Fundamentus",
    url: "https://www.fundamentus.com.br/",
    descricao: "Indicadores fundamentalistas de FIIs e ações",
  },
  "ibge": {
    nome: "IBGE",
    url: "https://servicodados.ibge.gov.br/api/v3/",
    descricao: "Calendário e dados do IBGE (IPCA, calendário)",
  },
  "prospecto": {
    nome: "Prospecto da Oferta",
    url: "",
    descricao: "Termos econômicos extraídos do prospecto da oferta",
  },
};

export function fonteDaUrl(url: string, extra?: Record<string, string>): FonteInfo {
  for (const [, info] of Object.entries(FONTES_CATALOGO)) {
    if (url.includes(info.url) || info.url.includes(url)) {
      if (extra) {
        return { ...info, ...extra };
      }
      return info;
    }
  }
  return {
    nome: extra?.nome || "Fonte não catalogada",
    url: url,
    descricao: extra?.descricao || "",
  };
}
