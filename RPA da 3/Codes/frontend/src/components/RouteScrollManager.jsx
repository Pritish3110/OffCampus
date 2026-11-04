import { useEffect, useLayoutEffect, useRef } from "react";
import { useLocation } from "react-router-dom";

const STORAGE_KEY = "job_automation_scroll_positions";

function readPositions() {
  try {
    return JSON.parse(sessionStorage.getItem(STORAGE_KEY) || "{}");
  } catch {
    return {};
  }
}

export default function RouteScrollManager() {
  const location = useLocation();
  const positionsRef = useRef(readPositions());

  useEffect(() => {
    const pageKey = `${location.pathname}${location.search}`;
    const savePosition = () => {
      positionsRef.current[pageKey] = window.scrollY;
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(positionsRef.current));
    };

    window.addEventListener("scroll", savePosition, { passive: true });
    return () => {
      savePosition();
      window.removeEventListener("scroll", savePosition);
    };
  }, [location.pathname, location.search]);

  useLayoutEffect(() => {
    const pageKey = `${location.pathname}${location.search}`;
    const nextPosition = positionsRef.current[pageKey] ?? 0;
    window.requestAnimationFrame(() => {
      window.scrollTo({ top: nextPosition, behavior: "auto" });
    });
  }, [location.key, location.pathname, location.search]);

  return null;
}
