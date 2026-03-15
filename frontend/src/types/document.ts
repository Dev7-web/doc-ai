export interface CloudExports {
  gcs_output_uri?: string | null;
  bigquery_table?: string | null;
}

export interface DocumentLinks {
  detail: string;
  file: string;
  text: string;
  raw_json: string;
}

export interface ArtifactLocations {
  stored_pdf: string;
  text_file: string;
  raw_json: string;
  structured_fields: string;
  metadata_file: string;
}

export interface DocumentSummary {
  id: string;
  file_name: string;
  status: string;
  created_at: string;
  file_size_bytes: number;
  page_count: number;
  entity_count: number;
  processor_id: string;
  cloud_exports: CloudExports;
  links: DocumentLinks;
}

export interface DocumentDetail extends DocumentSummary {
  extracted_text_preview: string;
  extracted_text: string;
  structured_fields: Record<string, string | number | null>;
  raw_output: Record<string, unknown>;
  artifact_locations: ArtifactLocations;
}

export interface UploadDocumentResponse {
  message: string;
  document: DocumentDetail;
}
