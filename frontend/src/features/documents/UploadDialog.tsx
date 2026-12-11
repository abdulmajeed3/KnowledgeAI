import { useCallback, useRef, useState } from 'react';
import { Upload, File, X, CheckCircle } from 'lucide-react';
import {
  Dialog,
  DialogContent,
  DialogFooter,
} from '@/components/ui/Dialog';
import { Button } from '@/components/ui/Button';
import { useToast } from '@/components/ui/Toast';
import { documents as documentsApi, ApiError } from '@/services/api';
import { formatBytes, validateFileExtension } from '@/lib/utils';

interface UploadDialogProps {
  open: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

export function UploadDialog({ open, onClose, onSuccess }: UploadDialogProps) {
  const toast = useToast();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [dragOver, setDragOver] = useState(false);

  const handleClose = () => {
    if (uploading) return;
    setSelectedFile(null);
    setValidationError(null);
    onClose();
  };

  const validateAndSet = (file: File) => {
    const err = validateFileExtension(file.name);
    setValidationError(err);
    setSelectedFile(file);
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) validateAndSet(file);
  };

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file) validateAndSet(file);
  }, []);

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(true);
  };

  const handleDragLeave = () => setDragOver(false);

  const handleUpload = async () => {
    if (!selectedFile || validationError) return;

    setUploading(true);
    try {
      await documentsApi.upload(selectedFile);
      toast.success('Document uploaded', 'Processing will begin shortly.');
      setSelectedFile(null);
      setValidationError(null);
      onSuccess();
    } catch (err) {
      const msg = err instanceof ApiError ? err.detail : 'Upload failed. Please try again.';
      toast.error('Upload failed', msg);
    } finally {
      setUploading(false);
    }
  };

  return (
    <Dialog
      open={open}
      onClose={handleClose}
      title="Upload Document"
      description="Supported formats: PDF, TXT, Markdown, DOCX (max 50 MB)"
    >
      <DialogContent>
        {/* Drop zone */}
        <div
          className={`
            relative flex flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed
            p-8 transition-colors cursor-pointer
            ${dragOver
              ? 'border-indigo-400 bg-indigo-50'
              : 'border-gray-300 hover:border-indigo-400 hover:bg-gray-50'
            }
          `}
          onDrop={handleDrop}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onClick={() => fileInputRef.current?.click()}
          role="button"
          tabIndex={0}
          aria-label="Drop a file here or click to select"
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') fileInputRef.current?.click();
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.txt,.md,.docx"
            className="sr-only"
            onChange={handleFileChange}
            aria-label="Choose file to upload"
          />
          <div className="rounded-full bg-indigo-50 p-3">
            <Upload className="h-6 w-6 text-indigo-600" />
          </div>
          <div className="text-center">
            <p className="text-sm font-medium text-gray-700">
              Drop a file here, or <span className="text-indigo-600">browse</span>
            </p>
            <p className="text-xs text-gray-400 mt-1">.pdf · .txt · .md · .docx</p>
          </div>
        </div>

        {/* Selected file */}
        {selectedFile && (
          <div
            className={`mt-4 flex items-center gap-3 rounded-lg border p-3 ${
              validationError ? 'border-red-200 bg-red-50' : 'border-gray-200 bg-gray-50'
            }`}
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-white border border-gray-200 shrink-0">
              <File className="h-4 w-4 text-gray-500" />
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-gray-900 truncate">{selectedFile.name}</p>
              <p className="text-xs text-gray-400">{formatBytes(selectedFile.size)}</p>
            </div>
            {!validationError && (
              <CheckCircle className="h-5 w-5 text-green-500 shrink-0" />
            )}
            <button
              onClick={(e) => {
                e.stopPropagation();
                setSelectedFile(null);
                setValidationError(null);
                if (fileInputRef.current) fileInputRef.current.value = '';
              }}
              className="p-1 rounded-lg text-gray-400 hover:text-gray-600 hover:bg-gray-100 transition-colors"
              aria-label="Remove selected file"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        {validationError && (
          <p className="mt-2 text-xs text-red-600" role="alert">{validationError}</p>
        )}
      </DialogContent>

      <DialogFooter>
        <Button variant="secondary" onClick={handleClose} disabled={uploading}>
          Cancel
        </Button>
        <Button
          onClick={handleUpload}
          disabled={!selectedFile || !!validationError}
          loading={uploading}
          icon={<Upload className="h-4 w-4" />}
        >
          {uploading ? 'Uploading…' : 'Upload'}
        </Button>
      </DialogFooter>
    </Dialog>
  );
}
