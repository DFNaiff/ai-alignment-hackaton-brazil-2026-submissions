import { useEffect, useState } from "react";
import { parseHash, type Route } from "./util";
import RunList from "./RunList";
import RunView from "./RunView";
import Compare from "./Compare";

type Theme = "system" | "light" | "dark";

function useTheme(): [Theme, () => void] {
  const [theme, setTheme] = useState<Theme>(() => (localStorage.getItem("cv-theme") as Theme) || "system");
  useEffect(() => {
    if (theme === "system") {
      delete document.documentElement.dataset.theme;
      localStorage.removeItem("cv-theme");
    } else {
      document.documentElement.dataset.theme = theme;
      localStorage.setItem("cv-theme", theme);
    }
  }, [theme]);
  const next = () => setTheme((t) => (t === "system" ? "light" : t === "light" ? "dark" : "system"));
  return [theme, next];
}

export default function App() {
  const [route, setRoute] = useState<Route>(() => parseHash(location.hash));
  const [theme, cycleTheme] = useTheme();
  useEffect(() => {
    const on = () => setRoute(parseHash(location.hash));
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);

  return (
    <div className="app">
      <div className="topbar">
        <div className="brand">
          Contemplative Village <span>· viewer</span>
        </div>
        <nav className="row">
          <a href="#/" className={route.page === "runs" ? "active" : ""}>Runs</a>
          <a href="#/compare" className={route.page === "compare" ? "active" : ""}>Compare</a>
          {route.page === "run" && <a className="active mono" href={location.hash}>{route.id}</a>}
        </nav>
        <div className="spacer" />
        <button onClick={cycleTheme} title="Theme: system → light → dark">
          {theme === "system" ? "◐ system" : theme === "light" ? "☀ light" : "☾ dark"}
        </button>
      </div>
      {route.page === "runs" && <RunList />}
      {route.page === "run" && route.id && <RunView key={route.id} id={route.id} params={route.params} />}
      {route.page === "compare" && <Compare params={route.params} />}
    </div>
  );
}
