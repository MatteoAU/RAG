import { createContext, useContext, useState, useEffect } from 'react';
import { login as apiLogin } from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
    const [token, setToken] = useState(localStorage.getItem('rag_token'));
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    const isAuthenticated = !!token;

    const login = async (username, password) => {
        setLoading(true);
        setError('');
        try {
            const res = await apiLogin(username, password);
            const { access_token } = res.data;
            localStorage.setItem('rag_token', access_token);
            setToken(access_token);
            return true;
        } catch (err) {
            setError(err.response?.data?.detail || 'Login fallito');
            return false;
        } finally {
            setLoading(false);
        }
    };

    const logout = () => {
        localStorage.removeItem('rag_token');
        setToken(null);
    };

    return (
        <AuthContext.Provider value={{ token, isAuthenticated, login, logout, loading, error }}>
            {children}
        </AuthContext.Provider>
    );
}

export const useAuth = () => useContext(AuthContext);
