import { useState } from "react";
import { Eye, EyeOff } from "lucide-react";

export default function AuthField({
  label,
  name,
  type = "text",
  value,
  onChange,
  error,
  autoComplete,
  required = false
}) {
  const [visible, setVisible] = useState(false);
  const isPassword = type === "password";

  return (
    <label className="block">
      <div className="relative">
        <input
          name={name}
          type={isPassword && visible ? "text" : type}
          value={value}
          onChange={onChange}
          autoComplete={autoComplete}
          required={required}
          placeholder=" "
          className={`peer input-shell h-14 pb-2 pt-6 ${isPassword ? "pr-14" : ""} ${error ? "border-red-500/60" : ""}`}
        />
        <span className="pointer-events-none absolute left-4 top-[15px] text-[11px] uppercase tracking-[0.14em] muted-text transition-all duration-150 peer-placeholder-shown:top-1/2 peer-placeholder-shown:-translate-y-1/2 peer-placeholder-shown:text-sm peer-placeholder-shown:normal-case peer-placeholder-shown:tracking-normal peer-focus:top-[15px] peer-focus:translate-y-0 peer-focus:text-[11px] peer-focus:uppercase peer-focus:tracking-[0.14em] peer-[:not(:placeholder-shown)]:top-[15px] peer-[:not(:placeholder-shown)]:translate-y-0 peer-[:not(:placeholder-shown)]:text-[11px] peer-[:not(:placeholder-shown)]:uppercase peer-[:not(:placeholder-shown)]:tracking-[0.14em]">
          {label}
        </span>
        {isPassword ? (
          <button
            type="button"
            onClick={() => setVisible((current) => !current)}
            className="absolute right-4 top-1/2 -translate-y-1/2 muted-text transition hover:opacity-80"
          >
            {visible ? <EyeOff size={18} /> : <Eye size={18} />}
          </button>
        ) : null}
      </div>
      {error ? <p className="mt-2 text-sm text-red-600">{error}</p> : null}
    </label>
  );
}
