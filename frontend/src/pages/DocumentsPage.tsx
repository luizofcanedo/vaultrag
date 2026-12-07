import React, { useCallback, useEffect, useState } from 'react';
import { FileText, Lock, Plus, Trash2, Upload, X } from 'lucide-react';
import { ApiError, api } from '../api/client';
import { DepartmentBadge } from '../components/DepartmentBadge';
import { useAuth } from '../context/AuthContext';
import type { Department, DocumentItem } from '../types';

const ALL_DEPARTMENTS: Department[] = ['public', 'finance', 'sales', 'engineering'];

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export const DocumentsPage: React.FC = () => {
  const { user } = useAuth();
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [filterDept, setFilterDept] = useState<string>('all');
  const [error, setError] = useState<string | null>(null);

  // Upload modal state
  const [modalOpen, setModalOpen] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [department, setDepartment] = useState<Department>('public');
  const [title, setTitle] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const loadDocs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.listDocuments();
      setDocs(list);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to load documents.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDocs();
  }, [loadDocs, user?.email]);

  if (!user) return null;
  const isAdmin = user.role === 'admin';

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setUploadError(null);
    try {
      await api.uploadDocument(file, department, title);
      setModalOpen(false);
      setFile(null);
      setTitle('');
      setDepartment('public');
      await loadDocs();
    } catch (err) {
      setUploadError(err instanceof ApiError ? err.detail : 'Upload failed.');
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (doc: DocumentItem) => {
    if (!window.confirm(`Remove "${doc.title}" and all ${doc.chunk_count} indexed chunks?`)) {
      return;
    }
    try {
      await api.deleteDocument(doc.id);
      await loadDocs();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to delete document.');
    }
  };

  const filteredDocs =
    filterDept === 'all' ? docs : docs.filter((d) => d.department === filterDept);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[#0F172A]">Documents</h1>
          <p className="mt-1 text-sm text-[#64748B]">
            Indexed knowledge corpus scoped to your authorized departments.
          </p>
        </div>
        {isAdmin && (
          <button
            type="button"
            onClick={() => setModalOpen(true)}
            className="inline-flex items-center gap-1.5 self-start rounded-lg bg-[#2563EB] px-3.5 py-2 text-sm font-medium text-white transition hover:bg-blue-700"
          >
            <Plus className="h-4 w-4" />
            <span>Upload Document</span>
          </button>
        )}
      </div>

      {/* Non-admin privacy note */}
      {!isAdmin && (
        <div className="flex items-center gap-2.5 rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] px-4 py-3 text-xs text-[#64748B]">
          <Lock className="h-4 w-4 shrink-0 text-[#64748B]" />
          <span>
            Showing documents permitted for your role ({user.allowed_departments.join(', ')}). Raw
            file downloads and ingestion controls are restricted to administrators.
          </span>
        </div>
      )}

      {/* Department filter pills */}
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => setFilterDept('all')}
          className={`rounded-md px-3 py-1.5 text-xs font-medium transition border ${
            filterDept === 'all'
              ? 'border-[#0F172A] bg-[#0F172A] text-white'
              : 'border-[#E2E8F0] bg-white text-[#64748B] hover:text-[#0F172A]'
          }`}
        >
          All ({docs.length})
        </button>
        {user.allowed_departments.map((dept) => {
          const count = docs.filter((d) => d.department === dept).length;
          return (
            <button
              key={dept}
              type="button"
              onClick={() => setFilterDept(dept)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition border ${
                filterDept === dept
                  ? 'border-[#2563EB] bg-blue-50 text-[#2563EB]'
                  : 'border-[#E2E8F0] bg-white text-[#64748B] hover:text-[#0F172A]'
              }`}
            >
              {dept.charAt(0).toUpperCase() + dept.slice(1)} ({count})
            </button>
          );
        })}
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Document table */}
      <div className="overflow-hidden rounded-xl border border-[#E2E8F0] bg-[#FFFFFF] shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-[#E2E8F0] text-left text-sm">
            <thead className="bg-[#F8FAFC] text-xs font-medium uppercase tracking-wider text-[#64748B]">
              <tr>
                <th className="px-5 py-3">Document</th>
                <th className="px-5 py-3">Department</th>
                <th className="px-5 py-3">Chunks</th>
                <th className="px-5 py-3">Size</th>
                <th className="px-5 py-3">Indexed</th>
                {isAdmin && <th className="px-5 py-3 text-right">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E2E8F0]">
              {loading ? (
                <tr>
                  <td
                    colSpan={isAdmin ? 6 : 5}
                    className="px-5 py-10 text-center text-sm text-[#64748B]"
                  >
                    Loading documents...
                  </td>
                </tr>
              ) : filteredDocs.length === 0 ? (
                <tr>
                  <td
                    colSpan={isAdmin ? 6 : 5}
                    className="px-5 py-10 text-center text-sm text-[#64748B]"
                  >
                    No documents found for this department filter.
                  </td>
                </tr>
              ) : (
                filteredDocs.map((doc) => (
                  <tr key={doc.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3.5">
                      <div className="flex items-start gap-2.5">
                        <FileText className="mt-0.5 h-4 w-4 shrink-0 text-[#64748B]" />
                        <div>
                          <div className="font-medium text-[#0F172A]">{doc.title}</div>
                          <div className="font-mono text-xs text-[#64748B]">{doc.filename}</div>
                        </div>
                      </div>
                    </td>
                    <td className="px-5 py-3.5">
                      <DepartmentBadge value={doc.department} size="sm" />
                    </td>
                    <td className="px-5 py-3.5 font-mono text-xs text-[#0F172A]">
                      {doc.chunk_count}
                    </td>
                    <td className="px-5 py-3.5 font-mono text-xs text-[#64748B]">
                      {formatBytes(doc.file_size_bytes)}
                    </td>
                    <td className="px-5 py-3.5 text-xs text-[#64748B]">
                      {new Date(doc.created_at).toLocaleDateString()}
                    </td>
                    {isAdmin && (
                      <td className="px-5 py-3.5 text-right">
                        <button
                          type="button"
                          onClick={() => void handleDelete(doc)}
                          title="Delete document"
                          className="rounded-md p-1.5 text-[#64748B] transition hover:bg-red-50 hover:text-red-600"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </td>
                    )}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Admin Upload Modal */}
      {modalOpen && isAdmin && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true">
          <div
            className="fixed inset-0 bg-slate-900/25 backdrop-blur-[1px]"
            onClick={() => setModalOpen(false)}
          />
          <div className="relative z-10 w-full max-w-md rounded-xl border border-[#E2E8F0] bg-[#FFFFFF] p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-semibold text-[#0F172A]">Upload Document</h2>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="rounded-md p-1 text-[#64748B] hover:bg-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleUpload} className="space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#0F172A]">
                  File (.pdf, .md, or .txt)
                </label>
                <label className="flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed border-slate-300 bg-[#F8FAFC] px-4 py-6 text-center transition hover:border-[#2563EB]">
                  <Upload className="mb-2 h-5 w-5 text-[#64748B]" />
                  <span className="text-xs font-medium text-[#0F172A]">
                    {file ? file.name : 'Choose a file to parse, chunk, and index'}
                  </span>
                  <span className="mt-1 text-[11px] text-[#64748B]">Max 15 MB</span>
                  <input
                    type="file"
                    accept=".pdf,.md,.txt"
                    className="hidden"
                    onChange={(e) => setFile(e.target.files?.[0] || null)}
                  />
                </label>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#0F172A]">
                  Target Department (RBAC Scope)
                </label>
                <select
                  value={department}
                  onChange={(e) => setDepartment(e.target.value as Department)}
                  className="w-full rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-sm text-[#0F172A] focus:border-[#2563EB] focus:outline-none"
                >
                  {ALL_DEPARTMENTS.map((d) => (
                    <option key={d} value={d}>
                      {d.charAt(0).toUpperCase() + d.slice(1)}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#0F172A]">
                  Custom Title (Optional)
                </label>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Derived automatically if left blank"
                  className="w-full rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-sm text-[#0F172A] focus:border-[#2563EB] focus:outline-none"
                />
              </div>

              {uploadError && (
                <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                  {uploadError}
                </div>
              )}

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="rounded-lg border border-[#E2E8F0] px-3.5 py-2 text-sm font-medium text-[#64748B] hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={!file || uploading}
                  className="rounded-lg bg-[#2563EB] px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  {uploading ? 'Indexing...' : 'Upload & Index'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
