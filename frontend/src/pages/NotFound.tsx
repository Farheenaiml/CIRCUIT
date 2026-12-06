import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="flex min-h-[60vh] flex-col items-start justify-center gap-4" data-testid="not-found">
      <span className="num text-[64px] font-semibold leading-none text-elevated">404</span>
      <h1 className="text-2xl font-semibold text-fg">No record at this address.</h1>
      <p className="text-[14px] text-fg2">The page you requested does not exist.</p>
      <Button asChild variant="secondary"><Link to="/dashboard">Back to dashboard</Link></Button>
    </div>
  );
}
