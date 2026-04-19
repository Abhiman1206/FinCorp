import { Link } from "react-router-dom";

import GlassCard from "../components/GlassCard";

export default function NotFoundPage() {
  return (
    <div className="auth-screen">
      <GlassCard title="Page Not Found" subtitle="This route does not exist.">
        <p className="auth-copy">The page you are trying to access is unavailable.</p>
        <Link className="btn-primary" to="/valuate">
          Go to dashboard
        </Link>
      </GlassCard>
    </div>
  );
}
