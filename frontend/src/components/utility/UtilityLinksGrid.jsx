import { ExternalLink } from "lucide-react";
import { mediaUrl } from "../../lib/media";
import { utilityItemHref } from "../../lib/utility";

function faviconForUrl(href) {
  try {
    const u = new URL(href);
    return `https://www.google.com/s2/favicons?domain=${encodeURIComponent(u.hostname)}&sz=128`;
  } catch {
    return "";
  }
}

/**
 * Griglia link utili con logo (caricato o favicon del dominio).
 */
export default function UtilityLinksGrid({ items = [], emptyMessage = "Nessun link disponibile." }) {
  if (!items.length) {
    return (
      <p className="text-sm text-slate-500" data-testid="utility-links-empty">
        {emptyMessage}
      </p>
    );
  }

  return (
    <div
      className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 sm:gap-5"
      data-testid="utility-links-grid"
    >
      {items.map((item) => {
        const href = mediaUrl(utilityItemHref(item));
        const logo = mediaUrl(item.logoUrl) || faviconForUrl(href);
        return (
          <a
            key={item.id}
            href={href}
            target="_blank"
            rel="noopener noreferrer"
            className="group flex gap-4 items-center rounded-xl border border-slate-200 bg-white p-4 sm:p-5 shadow-sm transition hover:border-navy-400 hover:shadow-md focus:outline-none focus-visible:ring-2 focus-visible:ring-gold-400"
            data-testid="utility-link-card"
          >
            <span className="shrink-0 w-14 h-14 sm:w-16 sm:h-16 rounded-xl bg-slate-50 border border-slate-100 flex items-center justify-center overflow-hidden">
              {logo ? (
                <img
                  src={logo}
                  alt=""
                  className="w-9 h-9 sm:w-10 sm:h-10 object-contain"
                  loading="lazy"
                />
              ) : (
                <ExternalLink className="h-6 w-6 text-navy-600" aria-hidden />
              )}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block font-display text-base sm:text-lg font-semibold text-navy-800 leading-snug group-hover:text-navy-600">
                {item.title}
              </span>
              {item.description ? (
                <span className="block text-sm text-slate-600 mt-1 leading-relaxed line-clamp-2">
                  {item.description}
                </span>
              ) : null}
            </span>
            <ExternalLink
              className="h-4 w-4 shrink-0 text-slate-400 group-hover:text-navy-600"
              aria-hidden
            />
          </a>
        );
      })}
    </div>
  );
}
