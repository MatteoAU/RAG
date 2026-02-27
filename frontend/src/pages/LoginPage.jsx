import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function LoginPage() {
    const [username, setUsername] = useState('');
    const [password, setPassword] = useState('');
    const { login, loading, error } = useAuth();
    const navigate = useNavigate();

    const handleSubmit = async (e) => {
        e.preventDefault();
        const ok = await login(username, password);
        if (ok) navigate('/collections');
    };

    return (
        <div className="login-page">
            <div className="login-card">
                <h1 className="login-title">RAG</h1>
                <p className="login-subtitle">Neural Access Gateway</p>

                <form className="login-form" onSubmit={handleSubmit}>
                    {error && <div className="login-error">{error}</div>}

                    <div className="form-group">
                        <label className="form-label">Username</label>
                        <input
                            id="login-username"
                            className="cyber-input"
                            type="text"
                            placeholder="Enter your identity..."
                            value={username}
                            onChange={(e) => setUsername(e.target.value)}
                            autoFocus
                            required
                        />
                    </div>

                    <div className="form-group">
                        <label className="form-label">Password</label>
                        <input
                            id="login-password"
                            className="cyber-input"
                            type="password"
                            placeholder="Enter access code..."
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            required
                        />
                    </div>

                    <button
                        id="login-submit"
                        className="btn btn-primary login-btn"
                        type="submit"
                        disabled={loading}
                    >
                        {loading ? 'Authenticating...' : 'Access System'}
                    </button>
                </form>
            </div>
        </div>
    );
}
