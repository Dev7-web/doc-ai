import { DatabaseZap, FileSearch, ShieldCheck } from "lucide-react";

import styles from "./HeroPanel.module.css";

interface HeroPanelProps {
  totalDocuments: number;
}

export function HeroPanel({ totalDocuments }: HeroPanelProps) {
  return (
    <section className={styles.hero}>
      <div className={styles.copyBlock}>
        <span className={styles.eyebrow}>Document intelligence workspace</span>
        <h1 className={styles.title}>Upload, inspect, and operationalize your Document AI pipeline.</h1>
        <p className={styles.description}>
          This dashboard wraps the Python processing pipeline with a cleaner operator view. Upload a document,
          review the extracted text and raw JSON, and keep the artifacts organized for follow-up analysis.
        </p>

        <div className={styles.statRow}>
          <div>
            <span className={styles.statValue}>{totalDocuments}</span>
            <span className={styles.statLabel}>processed workspaces</span>
          </div>
          <div>
            <span className={styles.statValue}>PDF + JSON + text</span>
            <span className={styles.statLabel}>saved for every run</span>
          </div>
        </div>
      </div>

      <div className={styles.featurePanel}>
        <article className={styles.featureCard}>
          <FileSearch size={20} />
          <div>
            <strong>Artifact visibility</strong>
            <p>See the original file, extracted text, flattened fields, and raw JSON from one place.</p>
          </div>
        </article>
        <article className={styles.featureCard}>
          <DatabaseZap size={20} />
          <div>
            <strong>Cloud export ready</strong>
            <p>Keep GCS and BigQuery as optional outputs without blocking local-first testing.</p>
          </div>
        </article>
        <article className={styles.featureCard}>
          <ShieldCheck size={20} />
          <div>
            <strong>Structured backend</strong>
            <p>Routes, controllers, services, and shared pipeline core are separated for maintainability.</p>
          </div>
        </article>
      </div>
    </section>
  );
}
