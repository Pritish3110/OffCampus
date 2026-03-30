import { getStatusTheme } from "../utils/statusTheme";

export default function StatusBadge({ status }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-semibold ${getStatusTheme(status).badge}`}
    >
      {status}
    </span>
  );
}
