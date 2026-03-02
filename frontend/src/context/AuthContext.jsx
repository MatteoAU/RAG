import { createContext, useContext, useState, useEffect } from 'react';
import { login as apiLogin, warmup as apiWarmup } from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
    const [token, setToken] = useState(localStorage.getItem('rag_token'));
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');
    const [isWarming, setIsWarming] = useState(false);

    const isAuthenticated = !!token;

    const triggerWarmup = async () => {
        // Warmup in background - non blocca l'utente
        setIsWarming(true);
        try {
            await apiWarmup();
            console.log('LLM warmup completed');
        } catch (err) {
            console.warn('Warmup failed (non-blocking):', err.message);
        } finally {
            setIsWarming(false);
        }
    };

    const login = async (username, password) => {
        setLoading(true);
        setError('');
        try {
            const res = await apiLogin(username, password);
            const { access_token } = res.data;
            localStorage.setItem('rag_token', access_token);
            setToken(access_token);

            // Trigger warmup in background dopo il login
            triggerWarmup();

            return true;
        } catch (err) {
            setError(err.response?.data?.detail || 'Login fallito');
            return false;
        } finally {
            setLoading(false);
        }
    };

    // Warmup anche quando l'utente ricarica la pagina (già autenticato)
    useEffect(() => {
        if (isAuthenticated) {
            triggerWarmup();
        }
    }, []);

    const logout = () => {
        localStorage.removeItem('rag_token');
        setToken(null);
    };

    return (
        <AuthContext.Provider value={{ token, isAuthenticated, login, logout, loading, error, isWarming }}>
            {children}
        </AuthContext.Provider>
    );
}

export const useAuth = () => useContext(AuthContext);
