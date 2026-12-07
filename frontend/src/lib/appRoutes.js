/** Percorsi UI admin — prefisso `/amministrazione`. */
export const ADMIN_ROUTES = {
  root: "/amministrazione",
  login: "/amministrazione/login",
  forgotPassword: "/amministrazione/password-dimenticata",
  resetPassword: "/amministrazione/reimposta-password",
  dashboard: "/amministrazione",
  anagrafica: "/amministrazione/anagrafica",
  designazioni: "/amministrazione/designazioni",
  comunicazioniInterne: "/amministrazione/comunicazioni-interne",
  eventi: "/amministrazione/eventi",
  articoli: "/amministrazione/articoli",
  articolo: (id) => `/amministrazione/articoli/${id}`,
  articoloNuovo: "/amministrazione/articoli/new",
  messaggiSito: "/amministrazione/messaggi-sito",
  candidature: "/amministrazione/candidature",
  galleria: "/amministrazione/galleria",
  testimonianze: "/amministrazione/testimonianze",
  documenti: "/amministrazione/documenti",
  utility: "/amministrazione/utility",
  utilityEvento: (eventId) => `/amministrazione/utility/evento/${eventId}`,
  pagine: "/amministrazione/pagine",
  pagina: (id) => `/amministrazione/pagine/${id}`,
  impostazioni: "/amministrazione/impostazioni",
};

/** Percorsi area associati — prefisso `/area-associati`. */
export const PORTAL_ROUTES = {
  root: "/area-associati",
  login: "/area-associati/login",
  comunicazioniInterne: "/area-associati/comunicazioni-interne",
  calendario: "/area-associati/calendario",
  storicoArbitrale: "/area-associati/storico-arbitrale",
  materialiEventi: "/area-associati/materiale-eventi",
  /** @deprecated redirect → materialiEventi */
  documenti: "/area-associati/materiale-eventi",
  /** @deprecated redirect → materialiEventi */
  utility: "/area-associati/materiale-eventi",
  galleria: "/area-associati/galleria",
  premiEMenzioni: "/area-associati/premi-e-menzioni",
  messaggi: "/area-associati/messaggi",
  profilo: "/area-associati/profilo",
  comunicazione: (id) => `/area-associati/comunicazioni-interne?id=${id}`,
};
