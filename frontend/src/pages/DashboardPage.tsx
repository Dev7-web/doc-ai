import { startTransition, useEffect, useState } from "react";

import { MetricCard } from "../components/common/MetricCard";
import { HeroPanel } from "../components/dashboard/HeroPanel";
import { DocumentList } from "../components/documents/DocumentList";
import { DocumentWorkspace } from "../components/documents/DocumentWorkspace";
import { UploadCard } from "../components/upload/UploadCard";
import { fetchDocument, fetchDocuments, uploadDocument } from "../services/documents";
import { DocumentDetail, DocumentSummary } from "../types/document";

export function DashboardPage() {
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [selectedDocumentId, setSelectedDocumentId] = useState<string | null>(null);
  const [selectedDocument, setSelectedDocument] = useState<DocumentDetail | null>(null);
  const [isLoadingList, setIsLoadingList] = useState(true);
  const [isUploading, setIsUploading] = useState(false);
  const [isLoadingDetail, setIsLoadingDetail] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void loadDocuments();
  }, []);

  useEffect(() => {
    if (!selectedDocumentId) {
      setSelectedDocument(null);
      return;
    }

    void loadDocumentDetail(selectedDocumentId);
  }, [selectedDocumentId]);

  async function loadDocuments() {
    setIsLoadingList(true);
    setError(null);

    try {
      const nextDocuments = await fetchDocuments();
      setDocuments(nextDocuments);
      if (!selectedDocumentId && nextDocuments.length > 0) {
        setSelectedDocumentId(nextDocuments[0].id);
      }
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "Failed to load documents.");
    } finally {
      setIsLoadingList(false);
    }
  }

  async function loadDocumentDetail(documentId: string) {
    setIsLoadingDetail(true);
    setError(null);

    try {
      const detail = await fetchDocument(documentId);
      setSelectedDocument(detail);
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "Failed to load document details.");
    } finally {
      setIsLoadingDetail(false);
    }
  }

  async function handleUpload(file: File) {
    setIsUploading(true);
    setError(null);

    try {
      const response = await uploadDocument(file);
      startTransition(() => {
        setDocuments((current) => [response.document, ...current.filter((item) => item.id !== response.document.id)]);
        setSelectedDocumentId(response.document.id);
        setSelectedDocument(response.document);
      });
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "Failed to process the document.");
    } finally {
      setIsUploading(false);
    }
  }

  const totalPages = documents.reduce((sum, document) => sum + document.page_count, 0);
  const totalEntities = documents.reduce((sum, document) => sum + document.entity_count, 0);

  return (
    <main className="pageShell">
      <div className="ambientGlow ambientGlowLeft" />
      <div className="ambientGlow ambientGlowRight" />

      <div className="pageContent">
        <HeroPanel totalDocuments={documents.length} />

        <section className="metricGrid">
          <MetricCard label="Documents" value={String(documents.length)} hint="Workspaces currently stored locally" />
          <MetricCard label="Pages" value={String(totalPages)} hint="Total pages parsed by Document AI" />
          <MetricCard label="Entities" value={String(totalEntities)} hint="Structured entities extracted so far" />
        </section>

        {error ? <div className="errorBanner">{error}</div> : null}

        <section className="topGrid">
          <UploadCard isUploading={isUploading} onUpload={handleUpload} />
          <DocumentList
            documents={documents}
            selectedDocumentId={selectedDocumentId}
            isLoading={isLoadingList}
            onSelect={setSelectedDocumentId}
          />
        </section>

        <section className="workspaceSection">
          {isLoadingDetail && selectedDocumentId ? (
            <div className="loadingCard">Loading document workspace...</div>
          ) : (
            <DocumentWorkspace document={selectedDocument} />
          )}
        </section>
      </div>
    </main>
  );
}
