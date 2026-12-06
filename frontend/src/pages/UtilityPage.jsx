import { useEffect, useState } from "react";
import { fetchPublicUtility } from "../lib/api";
import { useDocumentTitle } from "../components/RouteDocumentTitle";
import PageBrandBar from "../components/PageBrandBar";
import PoloInfoSection from "../components/utility/PoloInfoSection";
import UtilityLinksGrid from "../components/utility/UtilityLinksGrid";
import DocumentsDownloadLayout from "../components/documents/DocumentsDownloadLayout";
import { Eyebrow, PageTitle, SectionTitle } from "@/design-system";

const sectionEyebrow = "text-sm font-semibold uppercase tracking-wider text-slate-500 mb-2";

export default function UtilityPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useDocumentTitle("Utility");

  useEffect(() => {
    fetchPublicUtility()
      .then(setData)
      .catch(() => setError("Impossibile caricare le risorse Utility."));
  }, []);

  return (
    <div data-testid="utility-page">
      <section className="relative bg-navy-700 text-white pt-6 pb-10 min-[1140px]:pt-12 overflow-hidden">
        <div className="absolute inset-0 overflow-hidden bg-pattern-stadio opacity-30" aria-hidden />
        <div className="relative max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 z-10">
          <PageBrandBar className="mb-6" tone="onDark" />
          <Eyebrow className="text-gold-300 mb-2">Risorse</Eyebrow>
          <PageTitle className="text-white mb-3">Utility</PageTitle>
          <p className="text-slate-200 text-base sm:text-lg max-w-2xl leading-relaxed">
            Polo atletico, link istituzionali e documentazione utile per chi vive la sezione.
          </p>
        </div>
      </section>

      <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-10 sm:py-14 space-y-14">
        {error && (
          <p className="text-sm text-red-600" data-testid="utility-page-error">
            {error}
          </p>
        )}
        {!data && !error && <p className="text-sm text-slate-500">Caricamento…</p>}

        {data && (
          <>
            <section aria-labelledby="utility-public-polo">
              <p className={sectionEyebrow}>Preparazione</p>
              <SectionTitle id="utility-public-polo" className="mb-5">
                Polo atletico
              </SectionTitle>
              <PoloInfoSection bodyHtml={data.polo?.bodyHtml || ""} />
            </section>

            <section aria-labelledby="utility-public-links" className="pt-4 border-t border-slate-200">
              <p className={sectionEyebrow}>Collegamenti</p>
              <SectionTitle id="utility-public-links" className="mb-2">
                Link utili
              </SectionTitle>
              <p className="text-slate-600 text-sm sm:text-base mb-6 max-w-2xl">
                Siti e servizi di riferimento per l&apos;attività arbitrale, con accesso diretto.
              </p>
              <UtilityLinksGrid items={data.link_utili || []} />
            </section>

            <section aria-labelledby="utility-public-docs" className="pt-4 border-t border-slate-200">
              <p className={sectionEyebrow}>Documentazione</p>
              <SectionTitle id="utility-public-docs" className="mb-2">
                Regolamenti e documenti
              </SectionTitle>
              <p className="text-slate-600 text-sm sm:text-base mb-6 max-w-2xl">
                Materiale normativo e moduli scaricabili della sezione.
              </p>
              <DocumentsDownloadLayout
                documents={data.documents || []}
                emptyMessage="Nessun documento pubblicato al momento."
              />
            </section>
          </>
        )}
      </div>
    </div>
  );
}
