import { apiRequest } from "./api";
import { DocumentDetail, DocumentSummary, UploadDocumentResponse } from "../types/document";

export function fetchDocuments(): Promise<DocumentSummary[]> {
  return apiRequest<DocumentSummary[]>("/documents");
}

export function fetchDocument(documentId: string): Promise<DocumentDetail> {
  return apiRequest<DocumentDetail>(`/documents/${documentId}`);
}

export function uploadDocument(file: File): Promise<UploadDocumentResponse> {
  const formData = new FormData();
  formData.append("document", file);

  return apiRequest<UploadDocumentResponse>("/documents/upload", {
    method: "POST",
    body: formData,
  });
}
