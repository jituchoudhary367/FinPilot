export interface Company {
  id: string;
  workspace_id: string;
  name: string;
  legal_name: string | null;
  description: string | null;
  sector: string;
  industry: string;
  country: string;
  exchange: string;
  currency: string;
  website: string | null;
  identifiers: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface Security {
  id: string;
  workspace_id: string;
  company_id: string;
  ticker: string;
  exchange: string;
  isin: string | null;
  currency: string;
  security_type: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface Portfolio {
  id: string;
  workspace_id: string;
  name: string;
  description: string | null;
  base_currency: string;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface PortfolioHolding {
  id: string;
  workspace_id: string;
  portfolio_id: string;
  security_id: string;
  quantity: string | number;
  average_purchase_price: string | number | null;
  currency: string;
  acquisition_date: string | null;
  created_at: string;
  updated_at: string;
}

export interface SourceRecord {
  id: string;
  name: string;
  provider_code: string;
  description: string | null;
  source_type: string;
  base_url: string | null;
  trust_tier: string;
  jurisdiction: string | null;
  documentation_url: string | null;
  licensing_notes: string | null;
  redistribution_notes: string | null;
  is_official_provider: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface EvidenceRecord {
  id: string;
  workspace_id: string;
  source_id: string;
  evidence_type: string;
  entity_type: string;
  entity_id: string | null;
  external_id: string | null;
  title: string | null;
  source_url: string | null;
  publication_date: string | null;
  retrieval_timestamp: string;
  content_hash: string | null;
  content_reference: string | null;
  excerpt: string | null;
  metadata: Record<string, unknown>;
  validation_status: string;
  created_at: string;
}
