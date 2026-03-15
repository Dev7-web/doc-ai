import styles from "./StatusPill.module.css";

interface StatusPillProps {
  status: string;
}

export function StatusPill({ status }: StatusPillProps) {
  const normalized = status.toLowerCase();
  const className = normalized === "completed" ? styles.success : styles.neutral;

  return <span className={`${styles.pill} ${className}`}>{status}</span>;
}
