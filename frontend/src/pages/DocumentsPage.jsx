import { useState, useEffect, useRef } from 'react';
import {
    listCollections,
    listDocuments,
    uploadDocument,
    uploadZip,
    deleteDocument,
    updateDocument,
} from '../services/api';
import { useToast } from '../context/ToastContext';
import Modal from '../components/Modal';
import {
    HiOutlineArrowUpTray,
    HiOutlineTrash,
    HiOutlineArrowPath,
    HiOutlineArchiveBox,
    HiOutlineDocumentText,
} from 'react-icons/hi2';

export default function DocumentsPage() {
    const [collections, setCollections] = useState([]);
    const [selectedDb, setSelectedDb] = useState('');
    const [documents, setDocuments] = useState([]);
    const [loading, setLoading] = useState(false);
    const [uploading, setUploading] = useState(false);
    const [deleteTarget, setDeleteTarget] = useState(null);
    const [deleting, setDeleting] = useState(false);
    const [updateTarget, setUpdateTarget] = useState(null);
    const [dragOver, setDragOver] = useState(false);
    const fileRef = useRef();
    const zipRef = useRef();
    const updateFileRef = useRef();
    const toast = useToast();

    useEffect(() => {
        listCollections()
            .then((res) => setCollections(res.data.collections))
            .catch(() => toast.error('Errore nel caricamento delle collections'));
    }, []);

    const fetchDocs = async (dbHash) => {
        if (!dbHash) return;
        setLoading(true);
        try {
            const res = await listDocuments(dbHash);
            setDocuments(res.data.documents);
        } catch (err) {
            toast.error('Errore nel caricamento dei documenti');
        } finally {
            setLoading(false);
        }
    };

    const handleSelectCollection = (e) => {
        const val = e.target.value;
        setSelectedDb(val);
        setDocuments([]);
        if (val) fetchDocs(val);
    };

    const handleUploadFile = async (file) => {
        if (!selectedDb || !file) return;
        setUploading(true);
        try {
            await uploadDocument(selectedDb, file);
            toast.success(`"${file.name}" caricato con successo`);
            fetchDocs(selectedDb);
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Errore upload');
        } finally {
            setUploading(false);
        }
    };

    const handleUploadZip = async (file) => {
        if (!selectedDb || !file) return;
        setUploading(true);
        try {
            const res = await uploadZip(selectedDb, file);
            toast.success(`ZIP elaborato: ${res.data.files_processed} file`);
            fetchDocs(selectedDb);
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Errore upload ZIP');
        } finally {
            setUploading(false);
        }
    };

    const handleDelete = async () => {
        if (!deleteTarget) return;
        setDeleting(true);
        try {
            await deleteDocument(selectedDb, deleteTarget.file_id);
            toast.success(`"${deleteTarget.filename}" eliminato`);
            setDeleteTarget(null);
            fetchDocs(selectedDb);
        } catch (err) {
            toast.error('Errore eliminazione');
        } finally {
            setDeleting(false);
        }
    };

    const handleUpdate = async (file) => {
        if (!updateTarget || !file) return;
        try {
            await updateDocument(selectedDb, updateTarget.file_id, file);
            toast.success(`"${updateTarget.filename}" aggiornato`);
            setUpdateTarget(null);
            fetchDocs(selectedDb);
        } catch (err) {
            toast.error('Errore aggiornamento');
        }
    };

    const handleDrop = (e) => {
        e.preventDefault();
        setDragOver(false);
        const file = e.dataTransfer.files[0];
        if (!file) return;
        if (file.name.endsWith('.zip')) {
            handleUploadZip(file);
        } else {
            handleUploadFile(file);
        }
    };

    return (
        <div>
            <div className="page-header">
                <h1 className="page-title">Documents</h1>
                <p className="page-subtitle">// upload and manage your knowledge files</p>
            </div>

            <div className="collection-selector">
                <div className="form-group" style={{ flex: 1, maxWidth: 400 }}>
                    <label className="form-label">Select Collection</label>
                    <select
                        id="doc-collection-select"
                        className="cyber-select"
                        value={selectedDb}
                        onChange={handleSelectCollection}
                    >
                        <option value="">— Choose a collection —</option>
                        {collections.map((col) => (
                            <option key={col.db_hash} value={col.db_hash}>
                                {col.display_name} ({col.db_hash.slice(0, 8)}...)
                            </option>
                        ))}
                    </select>
                </div>
            </div>

            {selectedDb && (
                <>
                    {/* UPLOAD ZONE */}
                    <div
                        className={`upload-zone ${dragOver ? 'dragover' : ''}`}
                        onDragOver={(e) => {
                            e.preventDefault();
                            setDragOver(true);
                        }}
                        onDragLeave={() => setDragOver(false)}
                        onDrop={handleDrop}
                    >
                        <div className="upload-icon">
                            <HiOutlineArrowUpTray />
                        </div>
                        <p className="upload-text">
                            <strong>Drag & drop</strong> files here, or use the buttons below
                        </p>
                        <p className="upload-hint">Supported: .pdf, .txt, .md, .docx, .zip</p>
                        <div className="upload-actions">
                            <input
                                ref={fileRef}
                                type="file"
                                className="file-input-hidden"
                                accept=".pdf,.txt,.md,.docx"
                                onChange={(e) => e.target.files[0] && handleUploadFile(e.target.files[0])}
                            />
                            <input
                                ref={zipRef}
                                type="file"
                                className="file-input-hidden"
                                accept=".zip"
                                onChange={(e) => e.target.files[0] && handleUploadZip(e.target.files[0])}
                            />
                            <button
                                className="btn btn-primary btn-sm"
                                onClick={() => fileRef.current?.click()}
                                disabled={uploading}
                            >
                                <HiOutlineDocumentText /> Upload File
                            </button>
                            <button
                                className="btn btn-secondary btn-sm"
                                onClick={() => zipRef.current?.click()}
                                disabled={uploading}
                            >
                                <HiOutlineArchiveBox /> Upload ZIP
                            </button>
                        </div>
                        {uploading && (
                            <div className="mt-2" style={{ display: 'flex', justifyContent: 'center' }}>
                                <div className="spinner" />
                            </div>
                        )}
                    </div>

                    {/* DOCUMENTS TABLE */}
                    {loading ? (
                        <div className="loading-spinner">
                            <div className="spinner" />
                        </div>
                    ) : documents.length === 0 ? (
                        <div className="empty-state">
                            <div className="empty-state-icon">📄</div>
                            <p className="empty-state-text">No documents found. Upload your first file.</p>
                        </div>
                    ) : (
                        <div className="cyber-table-wrap">
                            <table className="cyber-table">
                                <thead>
                                    <tr>
                                        <th>Filename</th>
                                        <th>File ID</th>
                                        <th>Chunks</th>
                                        <th>Actions</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {documents.map((doc) => (
                                        <tr key={doc.file_id}>
                                            <td style={{ fontWeight: 600 }}>{doc.filename}</td>
                                            <td>
                                                <span className="hash-badge">{doc.file_id.slice(0, 12)}...</span>
                                            </td>
                                            <td>{doc.chunks}</td>
                                            <td>
                                                <div className="actions-cell">
                                                    <button
                                                        className="btn-icon"
                                                        title="Update"
                                                        onClick={() => setUpdateTarget(doc)}
                                                    >
                                                        <HiOutlineArrowPath />
                                                    </button>
                                                    <button
                                                        className="btn-icon danger"
                                                        title="Delete"
                                                        onClick={() => setDeleteTarget(doc)}
                                                    >
                                                        <HiOutlineTrash />
                                                    </button>
                                                </div>
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    )}
                </>
            )}

            {/* DELETE MODAL */}
            <Modal
                open={!!deleteTarget}
                onClose={() => setDeleteTarget(null)}
                title="Delete Document"
                footer={
                    <>
                        <button className="btn btn-secondary" onClick={() => setDeleteTarget(null)}>
                            Cancel
                        </button>
                        <button className="btn btn-danger" onClick={handleDelete} disabled={deleting}>
                            {deleting ? 'Deleting...' : 'Delete'}
                        </button>
                    </>
                }
            >
                <p className="confirm-text">
                    Delete <span className="confirm-highlight">{deleteTarget?.filename}</span>?
                    <br />
                    All associated chunks will be removed from the vector database.
                </p>
            </Modal>

            {/* UPDATE MODAL */}
            <Modal
                open={!!updateTarget}
                onClose={() => setUpdateTarget(null)}
                title="Update Document"
                footer={
                    <button className="btn btn-secondary" onClick={() => setUpdateTarget(null)}>
                        Cancel
                    </button>
                }
            >
                <p className="confirm-text mb-2">
                    Replace <span className="confirm-highlight">{updateTarget?.filename}</span> with a new file:
                </p>
                <input
                    ref={updateFileRef}
                    type="file"
                    className="file-input-hidden"
                    accept=".pdf,.txt,.md,.docx"
                    onChange={(e) => e.target.files[0] && handleUpdate(e.target.files[0])}
                />
                <button
                    className="btn btn-primary"
                    onClick={() => updateFileRef.current?.click()}
                >
                    <HiOutlineArrowUpTray /> Choose New File
                </button>
            </Modal>
        </div>
    );
}
