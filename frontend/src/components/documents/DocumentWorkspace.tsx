import { useState } from "react";
import { Braces, FileCode2, FileText, ScanSearch } from "lucide-react";

import { resolveApiUrl } from "../../services/api";
import { DocumentDetail } from "../../types/document";
import styles from "./DocumentWorkspace.module.css";

interface DocumentWorkspaceProps {
  document: DocumentDetail | null;
}

const TABS = [
  { key: "overview", label: "Overview", icon: ScanSearch },
  { key: "text", label: "Text", icon: FileText },
  { key: "json", label: "JSON", icon: Braces },
] as const;

type WorkspaceTab = (typeof TABS)[number]["key"];

export function DocumentWorkspace({ document }: DocumentWorkspaceProps) {
  const [activeTab, setActiveTab] = useState<WorkspaceTab>("overview");

  if (!document) {
    return (
      <section className={styles.panel}>
        <div className={styles.placeholder}>
          <FileCode2 size={24} />
          <div>
            <strong>Select a document</strong>
            <p>Its preview, extracted text, field map, and raw JSON will appear here.</p>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section className={styles.panel}>
      <header className={styles.header}>
        <div>
          <span className={styles.eyebrow}>Workspace</span>
          <h2>{document.file_name}</h2>
          <p>Artifacts are stored locally and can be exported to GCS or BigQuery when enabled.</p>
        </div>
        <div className={styles.tabRow}>
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const active = tab.key === activeTab;
            return (
              <button
                key={tab.key}
                className={`${styles.tabButton} ${active ? styles.tabActive : ""}`}
                onClick={() => setActiveTab(tab.key)}
                type="button"
              >
                <Icon size={16} />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </header>

      <div className={styles.contentGrid}>
        <div className={styles.previewPanel}>
          <div className={styles.previewHeader}>
            <h3>Source preview</h3>
            <a href={resolveApiUrl(document.links.file)} target="_blank" rel="noreferrer">
              Open file
            </a>
          </div>
          <iframe className={styles.previewFrame} src={resolveApiUrl(document.links.file)} title={document.file_name} />
        </div>

        <div className={styles.detailPanel}>
          {activeTab === "overview" ? <OverviewTab document={document} /> : null}
          {activeTab === "text" ? <TextTab document={document} /> : null}
          {activeTab === "json" ? <JsonTab document={document} /> : null}
        </div>
      </div>
    </section>
  );
}

function OverviewTab({ document }: { document: DocumentDetail }) {
  return (
    <div className={styles.tabContent}>
      <div className={styles.statGrid}>
        <Stat label="Pages" value={String(document.page_count)} />
        <Stat label="Entities" value={String(document.entity_count)} />
        <Stat label="Processor" value={document.processor_id} />
        <Stat label="GCS Export" value={document.cloud_exports.gcs_output_uri || "disabled"} />
      </div>

      <div className={styles.section}>
        <h3>Structured fields</h3>
        <div className={styles.fieldsGrid}>
          {Object.entries(document.structured_fields).map(([key, value]) => (
            <div className={styles.fieldCard} key={key}>
              <span>{key}</span>
              <strong>{value === null || value === "" ? "Not found" : String(value)}</strong>
            </div>
          ))}
        </div>
      </div>

      <div className={styles.section}>
        <h3>Artifact locations</h3>
        <dl className={styles.artifactList}>
          <div>
            <dt>Stored PDF</dt>
            <dd>{document.artifact_locations.stored_pdf}</dd>
          </div>
          <div>
            <dt>Text file</dt>
            <dd>{document.artifact_locations.text_file}</dd>
          </div>
          <div>
            <dt>Raw JSON</dt>
            <dd>{document.artifact_locations.raw_json}</dd>
          </div>
          <div>
            <dt>Fields JSON</dt>
            <dd>{document.artifact_locations.structured_fields}</dd>
          </div>
        </dl>
      </div>
    </div>
  );
}

function TextTab({ document }: { document: DocumentDetail }) {
  return (
    <div className={styles.tabContent}>
      <div className={styles.section}>
        <h3>Extracted text</h3>
        <pre className={styles.codeBlock}>{document.extracted_text || "No text returned."}</pre>
      </div>
    </div>
  );
}

function JsonTab({ document }: { document: DocumentDetail }) {
  return (
    <div className={styles.tabContent}>
      <div className={styles.section}>
        <h3>Raw JSON output</h3>
        <pre className={styles.codeBlock}>{JSON.stringify(document.raw_output, null, 2)}</pre>
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className={styles.statCard}>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}
