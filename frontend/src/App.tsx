import { useEffect, useState } from "react";
import { api } from "./lib/api";
import type { Status } from "./lib/types";
import Landing from "./pages/Landing";
import Workspace from "./pages/Workspace";

const sessionFromUrl = () => window.location.hash.match(/^#\/s\/([a-f0-9]{32})$/)?.[1] ?? "";

export default function App() {
  const [id, setId] = useState(sessionFromUrl);
  const [status, setStatus] = useState<Status | null>(null);
  useEffect(() => {
    const onChange = () => setId(sessionFromUrl());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  useEffect(() => { api.status().then(setStatus).catch(() => setStatus(null)); }, [id]);

  return id
    ? <Workspace key={id} id={id} status={status} />
    : <Landing status={status} onOpen={(next) => { window.location.hash = `/s/${next}`; }} />;
}
