import { NavLink, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useEffect, useState } from 'react';
import { healthCheck } from '../services/api';
import {
    HiOutlineCircleStack,
    HiOutlineDocumentText,
    HiOutlineChatBubbleLeftRight,
    HiOutlineClock,
    HiOutlineArrowRightOnRectangle,
    HiOutlineCpuChip,
} from 'react-icons/hi2';

export default function Sidebar() {
    const { logout, isWarming } = useAuth();
    const navigate = useNavigate();
    const [health, setHealth] = useState(null);

    useEffect(() => {
        const check = () => {
            healthCheck()
                .then(() => setHealth(true))
                .catch(() => setHealth(false));
        };
        check();
        const interval = setInterval(check, 30000);
        return () => clearInterval(interval);
    }, []);

    const handleLogout = () => {
        logout();
        navigate('/login');
    };

    const links = [
        { to: '/collections', icon: <HiOutlineCircleStack />, label: 'Collections' },
        { to: '/documents', icon: <HiOutlineDocumentText />, label: 'Documents' },
        { to: '/chat', icon: <HiOutlineChatBubbleLeftRight />, label: 'Chat' },
        { to: '/history', icon: <HiOutlineClock />, label: 'History' },
    ];

    return (
        <aside className="sidebar">
            <div className="sidebar-header">
                <div className="sidebar-logo">RAG</div>
                <div className="sidebar-subtitle">Neural Interface</div>
            </div>

            <nav className="sidebar-nav">
                {links.map((link) => (
                    <NavLink
                        key={link.to}
                        to={link.to}
                        className={({ isActive }) =>
                            `sidebar-link ${isActive ? 'active' : ''}`
                        }
                    >
                        <span className="sidebar-link-icon">{link.icon}</span>
                        <span>{link.label}</span>
                    </NavLink>
                ))}
            </nav>

            <div className="sidebar-footer">
                <div className="sidebar-health">
                    <span
                        className={`health-dot ${health === true ? 'online' : health === false ? 'offline' : ''}`}
                    />
                    <span>{health === true ? 'SYSTEM ONLINE' : health === false ? 'SYSTEM OFFLINE' : 'CHECKING...'}</span>
                </div>
                {isWarming && (
                    <div className="sidebar-warmup">
                        <HiOutlineCpuChip className="warmup-icon spinning" />
                        <span>LLM WARMING UP...</span>
                    </div>
                )}
                <button className="logout-btn" onClick={handleLogout}>
                    <span className="sidebar-link-icon">
                        <HiOutlineArrowRightOnRectangle />
                    </span>
                    <span>Disconnect</span>
                </button>
            </div>
        </aside>
    );
}
