import { FormEvent, useId, useRef, useState } from "react";
import { CloudUpload, FileType2, LoaderCircle } from "lucide-react";

import styles from "./UploadCard.module.css";

interface UploadCardProps {
  isUploading: boolean;
  onUpload: (file: File) => Promise<void>;
}

export function UploadCard({ isUploading, onUpload }: UploadCardProps) {
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedFile || isUploading) {
      return;
    }

    await onUpload(selectedFile);
    setSelectedFile(null);
    if (inputRef.current) {
      inputRef.current.value = "";
    }
  }

  return (
    <section className={styles.card}>
      <div className={styles.header}>
        <span className={styles.iconWrap}>
          <CloudUpload size={22} />
        </span>
        <div>
          <h2>Upload a document</h2>
          <p>Supported inputs include PDF, TIFF, and common image formats.</p>
        </div>
      </div>

      <form className={styles.form} onSubmit={handleSubmit}>
        <label className={styles.dropZone} htmlFor={inputId}>
          <FileType2 size={22} />
          <div>
            <strong>{selectedFile ? selectedFile.name : "Choose a file to process"}</strong>
            <span>
              {selectedFile ? `${Math.round(selectedFile.size / 1024)} KB selected` : "Click to browse from your machine"}
            </span>
          </div>
        </label>

        <input
          id={inputId}
          ref={inputRef}
          className={styles.input}
          type="file"
          accept=".pdf,.tiff,.tif,.png,.jpg,.jpeg,.gif,.bmp,.webp"
          onChange={(event) => setSelectedFile(event.target.files?.[0] ?? null)}
        />

        <button className={styles.button} type="submit" disabled={!selectedFile || isUploading}>
          {isUploading ? <LoaderCircle className={styles.spinner} size={18} /> : <CloudUpload size={18} />}
          <span>{isUploading ? "Processing..." : "Process document"}</span>
        </button>
      </form>
    </section>
  );
}
