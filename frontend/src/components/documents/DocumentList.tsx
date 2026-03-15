import { FolderOpenDot } from "lucide-react";

import { StatusPill } from "../common/StatusPill";
import { DocumentSummary } from "../../types/document";
import styles from "./DocumentList.module.css";

interface DocumentListProps {
  documents: DocumentSummary[];
  selectedDocumentId: string | null;
  isLoading: boolean;
  onSelect: (documentId: string) => void;
}

export function DocumentList({
  documents,
  selectedDocumentId,
  isLoading,
  onSelect,
}: DocumentListProps) {
  return (
    <section className={styles.panel}>
      <div className={styles.header}>
        <div>
          <h2>Processed documents</h2>
          <p>Recent upload workspaces and their saved artifacts.</p>
        </div>
      </div>

      {isLoading ? (
        <div className={styles.emptyState}>Loading documents...</div>
      ) : documents.length === 0 ? (
        <div className={styles.emptyState}>
          <FolderOpenDot size={22} />
          <div>
            <strong>No documents yet</strong>
            <p>Your processed uploads will appear here.</p>
          </div>
        </div>
      ) : (
        <div className={styles.list}>
          {documents.map((document) => {
            const active = document.id === selectedDocumentId;
            return (
              <button
                key={document.id}
                className={`${styles.item} ${active ? styles.active : ""}`}
                onClick={() => onSelect(document.id)}
                type="button"
              >
                <div className={styles.itemHeader}>
                  <div>
                    <strong>{document.file_name}</strong>
                    <span>{new Date(document.created_at).toLocaleString()}</span>
                  </div>
                  <StatusPill status={document.status} />
                </div>

                <dl className={styles.metrics}>
                  <div>
                    <dt>Pages</dt>
                    <dd>{document.page_count}</dd>
                  </div>
                  <div>
                    <dt>Entities</dt>
                    <dd>{document.entity_count}</dd>
                  </div>
                  <div>
                    <dt>Size</dt>
                    <dd>{Math.max(1, Math.round(document.file_size_bytes / 1024))} KB</dd>
                  </div>
                </dl>
              </button>
            );
          })}
        </div>
      )}
    </section>
  );
}
