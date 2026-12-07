import { useEffect, useMemo, useState } from "react";
import { portalUtility } from "../../lib/portal-api";
import UtilityRtoSessions from "../../components/utility/UtilityRtoSessions";
import { PortalPageHeader, PortalSearchBar } from "../../components/portal/portal-ui";

function filterEventMaterial(sessions, query) {
  const q = (query || "").trim().toLowerCase();
  if (!q) return sessions;
  return sessions.filter((s) => {
    const haystack = [s.titolo, s.descrizione, s.tipo].filter(Boolean).join(" ").toLowerCase();
    return haystack.includes(q);
  });
}

export default function PortalMaterialiEventiPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");

  useEffect(() => {
    portalUtility()
      .then(setData)
      .catch(() => setData({ event_material: [] }))
      .finally(() => setLoading(false));
  }, []);

  const eventMaterial = useMemo(
    () => filterEventMaterial(data?.event_material || [], search),
    [data, search]
  );

  return (
    <div data-testid="portal-materiali-eventi-page">
      <PortalPageHeader
        title="Materiale eventi"
        description="Allegati e presentazioni delle sessioni e degli eventi sezionali a cui sei invitato."
      />

      {loading ? (
        <p className="text-sm text-slate-500">Caricamento…</p>
      ) : (
        <>
          <PortalSearchBar
            value={search}
            onChange={setSearch}
            placeholder="Cerca per titolo, descrizione o tipo evento…"
            testid="portal-materiali-eventi-search"
          />

          <UtilityRtoSessions
            sessions={eventMaterial}
            emptyMessage={
              search.trim()
                ? "Nessun evento corrisponde alla ricerca."
                : "Nessun materiale pubblicato al momento. Qui compariranno gli eventi con allegati."
            }
          />
        </>
      )}
    </div>
  );
}
