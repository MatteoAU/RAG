import { useState, useEffect } from 'react';
import { listCollections, createCollection, deleteCollection } from '../services/api';
import { useToast } from '../context/ToastContext';
import Modal from '../components/Modal';
import { HiOutlinePlus, HiOutlineTrash } from 'react-icons/hi2';

export default function CollectionsPage() {
    const [collections, setCollections] = useState([]);
    const [loading, setLoading] = useState(true);
    const [showCreate, setShowCreate] = useState(false);
    const [newName, setNewName] = useState('');
    const [creating, setCreating] = useState(false);
    const [deleteTarget, setDeleteTarget] = useState(null);
    const [deleting, setDeleting] = useState(false);
    const toast = useToast();

    const fetchCollections = async () => {
        try {
            const res = await listCollections();
            setCollections(res.data.collections);
        } catch (err) {
            toast.error('Errore nel caricamento delle collections');
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchCollections();
    }, []);

    const handleCreate = async () => {
        if (!newName.trim()) return;
        setCreating(true);
        try {
            await createCollection(newName.trim());
            toast.success(`Collection "${newName}" creata`);
            setNewName('');
            setShowCreate(false);
            fetchCollections();
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Errore nella creazione');
        } finally {
            setCreating(false);
        }
    };

    const handleDelete = async () => {
        if (!deleteTarget) return;
        setDeleting(true);
        try {
            await deleteCollection(deleteTarget.db_hash);
            toast.success(`Collection "${deleteTarget.display_name}" eliminata`);
            setDeleteTarget(null);
            fetchCollections();
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Errore nella eliminazione');
        } finally {
            setDeleting(false);
        }
    };

    return (
        <div>
            <div className="page-header">
                <h1 className="page-title">Vector Collections</h1>
                <p className="page-subtitle">// manage your knowledge databases</p>
            </div>

            <div className="collection-stats">
                <div className="stat-card">
                    <div className="stat-value">{collections.length}</div>
                    <div className="stat-label">Total Collections</div>
                </div>
                <div className="stat-card">
                    <div className="stat-value">
                        {collections.reduce((a, c) => a + (c.points_count || 0), 0)}
                    </div>
                    <div className="stat-label">Total Points</div>
                </div>
                {/* <div className="stat-card">
                    <div className="stat-value">
                        {collections.reduce((a, c) => a + (c.vectors_count || 0), 0)}
                    </div>
                    <div className="stat-label">Total Vectors</div>
                </div> */}
            </div>

            <div className="page-toolbar">
                <div />
                <button className="btn btn-primary" onClick={() => setShowCreate(true)}>
                    <HiOutlinePlus /> New Collection
                </button>
            </div>

            {loading ? (
                <div className="loading-spinner">
                    <div className="spinner" />
                </div>
            ) : collections.length === 0 ? (
                <div className="empty-state">
                    <div className="empty-state-icon">◇</div>
                    <p className="empty-state-text">No collections found. Create your first one.</p>
                </div>
            ) : (
                <div className="cyber-table-wrap">
                    <table className="cyber-table">
                        <thead>
                            <tr>
                                <th>Name</th>
                                <th>DB Hash</th>
                                <th>Points</th>
                                {/* <th>Vectors</th> */}
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            {collections.map((col) => (
                                <tr key={col.db_hash}>
                                    <td style={{ fontWeight: 600 }}>{col.display_name}</td>
                                    <td>
                                        <span className="hash-badge">{col.db_hash}</span>
                                    </td>
                                    <td>{col.points_count || 0}</td>
                                    {/* <td>{col.vectors_count || 0}</td> */}
                                    <td>
                                        <div className="actions-cell">
                                            <button
                                                className="btn-icon danger"
                                                title="Delete"
                                                onClick={() => setDeleteTarget(col)}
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

            {/* CREATE MODAL */}
            <Modal
                open={showCreate}
                onClose={() => setShowCreate(false)}
                title="New Collection"
                footer={
                    <>
                        <button className="btn btn-secondary" onClick={() => setShowCreate(false)}>
                            Cancel
                        </button>
                        <button
                            className="btn btn-primary"
                            onClick={handleCreate}
                            disabled={creating || !newName.trim()}
                        >
                            {creating ? 'Creating...' : 'Create'}
                        </button>
                    </>
                }
            >
                <div className="form-group">
                    <label className="form-label">Collection Name</label>
                    <input
                        id="new-collection-name"
                        className="cyber-input"
                        placeholder="Enter collection name..."
                        value={newName}
                        onChange={(e) => setNewName(e.target.value)}
                        onKeyDown={(e) => e.key === 'Enter' && handleCreate()}
                        autoFocus
                    />
                </div>
            </Modal>

            {/* DELETE CONFIRM */}
            <Modal
                open={!!deleteTarget}
                onClose={() => setDeleteTarget(null)}
                title="Confirm Deletion"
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
                    Are you sure you want to delete{' '}
                    <span className="confirm-highlight">{deleteTarget?.display_name}</span>?
                    <br />
                    This action cannot be undone. All documents and vectors will be lost.
                </p>
            </Modal>
        </div>
    );
}
