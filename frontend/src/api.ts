const API_BASE_URL = 'http://localhost:8000';
// In a real scenario, this comes from env vars or login state
const API_KEY = import.meta.env.VITE_API_KEY || 'default-dev-key'; 

const headers = {
  'Content-Type': 'application/json',
  'Authorization': `Bearer ${API_KEY}`
};

export async function fetchMacro() {
  const res = await fetch(`${API_BASE_URL}/macro`, { headers });
  if (!res.ok) throw new Error('Failed to fetch macro data');
  return res.json();
}

export async function fetchOffers(produto = '', limite = 50) {
  const url = new URL(`${API_BASE_URL}/ofertas`);
  if (produto && produto !== 'Todos') url.searchParams.append('produto', produto.toLowerCase());
  url.searchParams.append('limite', limite.toString());
  
  const res = await fetch(url.toString(), { headers });
  if (!res.ok) throw new Error('Failed to fetch offers');
  return res.json();
}

export async function fetchOffer360(id: string) {
  const res = await fetch(`${API_BASE_URL}/ofertas/${id}/360`, { headers });
  if (!res.ok) throw new Error('Failed to fetch offer details');
  return res.json();
}

export async function fetchOfferBriefing(id: string) {
  const res = await fetch(`${API_BASE_URL}/ofertas/${id}/briefing`, { headers });
  if (!res.ok) throw new Error('Failed to fetch offer briefing');
  return res.json();
}

export async function fetchQuality(limite = 100) {
  const url = new URL(`${API_BASE_URL}/qualidade/ofertas`);
  url.searchParams.append('limite', limite.toString());

  const res = await fetch(url.toString(), { headers });
  if (!res.ok) throw new Error('Failed to fetch quality data');
  return res.json();
}

export async function queryGraphRAG(query: string) {
  const res = await fetch(`${API_BASE_URL}/graphrag/query`, {
    method: 'POST',
    headers,
    body: JSON.stringify({ query })
  });
  if (!res.ok) throw new Error('Failed to query GraphRAG');
  return res.json();
}
