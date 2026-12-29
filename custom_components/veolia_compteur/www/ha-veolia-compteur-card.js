// Veolia Compteur Card · UI and both translations share one cache version.
const VERSION = "1.23.1";
const TAG = "veolia-compteur-card";
const periods = ["day", "week", "month", "year"];
const tabs = [...periods,"finances"];
const units = ["L", "m³", "€"];
const labels = {
  fr: {
    water:"Eau", day:"Jour", week:"Semaine", month:"Mois", year:"Année",
    compare:["vs veille","vs semaine préc.","vs mois préc.","mois comparables"],
    charts:["7 derniers jours","Semaine du relevé","Jours du mois","Mois de l’année"],
    pastCharts:["Sept jours","Jours de la semaine"], before:"Période précédente", after:"Période suivante", now:"Période actuelle", nowShort:"Actuel", back:"Revenir à la période actuelle",
    read:"Relevé", refresh:"Actualiser les relevés",
    waiting:"Actualisation…", sent:"Demande envoyée", failed:"Échec de la synchronisation. Vérifiez la connexion à Veolia.",
    nextSync:"Prochaine synchronisation prévue", lastSync:"Dernière synchronisation réussie",
    synced:"Synchronisation réussie", reauth:"Reconnectez Veolia dans les paramètres de Home Assistant.",
    busy:"Synchronisation en cours", wait:n=>`Réessayez dans ${n} s`, retryAt:"Nouvel essai possible",
    denied:"Vous n’avez pas accès à cette action.", gaps:"Jours sans relevé cette année",
    gapLabel:n=>n===1?"1 jour sans relevé":`${n} jours sans relevé`, missingCost:"Coût indisponible", partialBars:"Données partielles", fixedOnly:"Part fixe seule",
    noPrice:"Coût indisponible. Vérifiez le tarif du compteur.",
    waitingReading:"En attente du premier relevé de la période", recorderError:"Impossible de lire l’historique Home Assistant.",
    threshold:"du seuil journalier", prior:"de la semaine passée", projected:"de la prévision",
    forecast:"Prévision", forecastEnd:["Fin de mois","Fin d’année"], mean:"Moyenne", current:"Ce mois", annual:"Cette année", delta:"Écart",
    high:"Surconsommation", leak:"Fuite suspectée", leakHelp:"Vérifiez robinets et chasse d’eau", away:"Vacances", overdue:"Relevé en retard",
    noLeak:"Pas d’alerte fuite", noHigh:"Conso normale", volume:"volume", monthGap:"Écart du mois", yearGap:"Écart annuel",
    normal:"Normal", alert:"Alerte", more:"Détails du compteur", index:"Index", rate:"Tarif",
    history:"Historique", noHistory:"Historique indisponible", loading:"Chargement…",
    pendingTotal:"En attente du cumul Veolia", missingTotals:"Cumuls Veolia manquants",
    missing:"Sans relevé", partial:"partiel", mismatch:"Données Veolia à vérifier",
    metrics:["Moyenne · 7 j","Moyenne · 30 j","Moyenne · 90 j","Lun. – ven.","Week-end",
      "Pic journalier","Minimum journalier","Mois maximal","Mois minimal","Année précédente"],
    choose:"Choisissez un compteur dans l’éditeur de la carte.", none:"Aucun compteur Veolia détecté.",
    title:"Titre", meter:"Compteur", theme:"Apparence", auto:"Automatique", dark:"Nuit", light:"Clair", homeAssistant:"Thème Home Assistant",
    privacy:"Mode discret (masquer montants et vacances)",
    compact:"Version compacte", shrink:"Passer en vue compacte", expand:"Passer en vue complète", period:"Onglet initial", variant:"Unité initiale", today:"Aujourd’hui",
    cost:"Coût estimé", retry:"Réessayer", actual:"Consommation", previous:"Semaine précédente", lastYear:"Année précédente", fullMonth:"mois entier", limit:"Seuil", over:"au-dessus du seuil actuel", openDay:"Ouvrir ce jour", openMonth:"Ouvrir ce mois",
    days:"jours", stats:"Statistiques journalières", help:"Touchez une barre pour le détail",
    finances:"Finances", invoice:"Dernière facture TTC", next:"Prochain prélèvement", plan:"Échéancier",
    paid:"Confirmé", upcoming:"Prévu", unconfirmed:"Non confirmé", excluded:"Hors total",
    confirmed:"Confirmés", future:"À venir", noPlan:"Aucun échéancier",
    noData:"Échéancier indisponible", billed:"Dernier volume facturé", invoiced:"Factures TTC",
    billedYear:"Volume facturé", comparison:"Relevés − volume facturé", averagePrice:"Prix moyen TTC",
    difference:"Facture − estimation", annualBills:"Comparaison annuelle", invoiceDate:"Date de la facture",
    records:"Totaux des documents disponibles. Les variations portent sur les périodes comparables.",
    sameCycles:"À périodes comparables", noComparison:"Périodes non comparables ou non renseignées",
    debit:"Mensualisation", active:"Active", end:"Fin du plan", lastPaid:"Dernier paiement confirmé",
    usual:"Mensualité habituelle", noNext:"Aucun prélèvement prévu", tomorrow:"Demain",
    remaining:n=>`Dans ${n} jours`, paidOf:(a,b)=>`${a} payés sur ${b}`,
    pending:"Sans confirmation", nextMark:"Prochain", billedIndex:"Dernier index facturé",
    ignored:n=>`${n===1?"1 facture illisible ou en double est ignorée":`${n} factures illisibles ou en double sont ignorées`}. Les montants qui peuvent en dépendre restent inconnus.`,
    offline:"Données financières indisponibles pour le moment.",
    compareHelp:"Pourquoi ces tirets ?", priceHelp:"Prix moyen, frais fixes inclus, distinct du tarif configuré.",
    volumeHelp:"L’écart de volume exige une période datée et des relevés complets.",
    billHelp:"Le prix moyen exige une facture unique sur la même période et un volume non nul.",
    costHelp:"L’écart de coût exige une facture pour la même période, un tarif et des relevés complets.",
    priceTitle:"Prix de l’eau et prévisions", priceReliability:"Fiabilité du prix facturé",
    priceEstimate:"Prix moyen TTC estimé", priceExcludingFee:"Prix estimé hors abonnement",
    priceForecast:"Tarif des prévisions dès demain", priceAnnualTitle:"Prix moyen TTC par année",
    priceEvolution:"Évolution annuelle",
    priceFootnote:"Factures d’eau rapprochées uniquement. Une estimation n’est pas un tarif contractuel.",
    reliability:{confirmed:"Confirmé",estimated:"Estimé",global_estimate:"Estimation globale",unavailable:"Indisponible"},
    priceMatch:{
      confirmed:"Confirmé par les dates de facturation", estimated:"Estimé selon la date d’émission",
      no_period:"Période manquante ou incomplète", no_volume:"Volume facturé nul",
      no_invoice:"Facture indisponible", ambiguous:"Plusieurs rapprochements possibles",
      conflict:"Dates incompatibles", credit:"Avoir ou montant nul",
      outside_window:"Émission hors du délai de sept jours",
    },
    annualReason:{
      no_data:"Aucune période disponible", unmatched:"Facture ou période sans correspondance",
      ignored_invoice:"Facture ignorée, résultats incomplets",
      ambiguous:"Correspondances multiples ou périodes qui se chevauchent",
      invalid_dates:"Dates incohérentes ou futures", non_positive:"Avoir, montant nul ou volume nul",
      missing_average:"Une moyenne annuelle manque", missing_totals:"Totaux annuels manquants ou inutilisables",
      different_periods:"Périodes incomplètes ou non comparables",
    },
    forecastSource:{
      manual:"Tarif manuel", no_base:"Base manquante", no_match:"Manuel · non rapproché",
      missing_fee:"Manuel · abonnement requis", invalid_rate:"Manuel · prix invalide",
      stale:"Manuel · facture ancienne", dated:"Manuel · tarif daté",
      confirmed_bill:"Auto · facture confirmée", estimated_bill:"Auto · estimation",
    },
  },
  en: {
    water:"Water", day:"Day", week:"Week", month:"Month", year:"Year",
    compare:["vs prior day","vs prior week","vs prior month","matched months"],
    charts:["Last 7 days","Reading week","Days of the month","Months of the year"],
    pastCharts:["Seven days","Days of the week"], before:"Previous period", after:"Next period", now:"Current period", nowShort:"Current", back:"Back to the current period",
    read:"Reading", refresh:"Refresh readings",
    waiting:"Refreshing…", sent:"Request sent", failed:"Sync failed. Check the connection to Veolia.",
    nextSync:"Next scheduled sync", lastSync:"Last successful sync",
    synced:"Sync successful", reauth:"Reconnect Veolia in Home Assistant settings.",
    busy:"Sync in progress", wait:n=>`Try again in ${n} s`, retryAt:"Retry available",
    denied:"You do not have permission for this action.", gaps:"Days without readings this year",
    gapLabel:n=>n===1?"1 day without a reading":`${n} days without readings`, missingCost:"Cost unavailable", partialBars:"Partial data", fixedOnly:"Fixed charge only",
    noPrice:"Cost unavailable. Check the meter tariff.",
    waitingReading:"Waiting for the first reading of the period", recorderError:"Could not load Home Assistant history.",
    threshold:"of daily limit", prior:"of last week", projected:"of forecast",
    forecast:"Forecast", forecastEnd:["End of month","End of year"], mean:"Average", current:"This month", annual:"This year", delta:"Difference",
    high:"High usage", leak:"Suspected leak", leakHelp:"Check taps and toilet cistern", away:"Vacation", overdue:"Reading overdue",
    noLeak:"No leak alert", noHigh:"Normal usage", volume:"volume", monthGap:"Monthly difference", yearGap:"Yearly difference",
    normal:"Normal", alert:"Alert", more:"Meter details", index:"Index", rate:"Price",
    history:"History", noHistory:"History unavailable", loading:"Loading…",
    pendingTotal:"Waiting for the Veolia total", missingTotals:"Missing Veolia totals",
    missing:"No reading", partial:"partial", mismatch:"Check Veolia data",
    metrics:["7-day average","30-day average","90-day average","Mon – Fri","Weekend",
      "Daily peak","Daily low","Peak month","Lowest month","Previous year"],
    choose:"Select a meter in the card editor.", none:"No Veolia meter detected.",
    title:"Title", meter:"Meter", theme:"Appearance", auto:"Automatic", dark:"Dark", light:"Light", homeAssistant:"Home Assistant theme",
    privacy:"Privacy mode (hide amounts and vacation alerts)",
    compact:"Compact layout", shrink:"Switch to the compact view", expand:"Switch to the full view", period:"Initial tab", variant:"Initial unit", today:"Today",
    cost:"Estimated cost", retry:"Retry", actual:"Consumption", previous:"Previous week", lastYear:"Previous year", fullMonth:"full month", limit:"Threshold", over:"above the current threshold", openDay:"Open this day", openMonth:"Open this month",
    days:"days", stats:"Daily statistics", help:"Tap a bar for details",
    finances:"Finances", invoice:"Last invoice incl. tax", next:"Next instalment", plan:"Payment schedule",
    paid:"Confirmed", upcoming:"Planned", unconfirmed:"Unconfirmed", excluded:"Excluded",
    confirmed:"Confirmed", future:"Upcoming", noPlan:"No payment plan",
    noData:"Payment schedule unavailable", billed:"Last billed volume", invoiced:"Invoices incl. tax",
    billedYear:"Billed volume", comparison:"Readings − billed volume", averagePrice:"Average price incl. tax",
    difference:"Invoice − estimate", annualBills:"Annual comparison", invoiceDate:"Invoice date",
    records:"Totals use available records. Changes use comparable periods.",
    sameCycles:"Comparable periods", noComparison:"Missing or non-comparable periods",
    debit:"Payment plan", active:"Active", end:"Plan ends", lastPaid:"Last confirmed payment",
    usual:"Usual instalment", noNext:"No upcoming payment", tomorrow:"Tomorrow",
    remaining:n=>`In ${n} days`, paidOf:(a,b)=>`${a} paid out of ${b}`,
    pending:"Not confirmed", nextMark:"Next", billedIndex:"Last billed index",
    ignored:n=>`${n===1?"1 unreadable or duplicate invoice is ignored":`${n} unreadable or duplicate invoices are ignored`}. Amounts that may depend on ${n===1?"it":"them"} stay unknown.`,
    offline:"Financial data is temporarily unavailable.",
    compareHelp:"Why are some values missing?", priceHelp:"Average includes fixed charges, not the configured rate.",
    volumeHelp:"Volume comparison needs a dated period and complete readings.",
    billHelp:"Average price needs one matching invoice and non-zero volume.",
    costHelp:"Cost comparison needs one matching invoice, complete readings and a rate for that period.",
    priceTitle:"Water prices and forecasts", priceReliability:"Billed price reliability",
    priceEstimate:"Estimated average price incl. tax", priceExcludingFee:"Estimated price excl. fixed fee",
    priceForecast:"Forecast price from tomorrow", priceAnnualTitle:"Average price incl. tax by year",
    priceEvolution:"Annual price change",
    priceFootnote:"Matched water invoices only. An estimate is not a contractual tariff.",
    reliability:{confirmed:"Confirmed",estimated:"Estimated",global_estimate:"Aggregate estimate",unavailable:"Unavailable"},
    priceMatch:{
      confirmed:"Confirmed by billing dates", estimated:"Estimated from issue date",
      no_period:"Missing or incomplete period", no_volume:"Zero billed volume",
      no_invoice:"Invoice unavailable", ambiguous:"Multiple possible matches",
      conflict:"Conflicting dates", credit:"Credit or zero amount",
      outside_window:"Issued outside the seven-day window",
    },
    annualReason:{
      no_data:"No periods available", unmatched:"Unmatched invoice or period",
      ignored_invoice:"Ignored invoice, incomplete results",
      ambiguous:"Multiple matches or overlapping periods",
      invalid_dates:"Inconsistent or future dates", non_positive:"Credit, zero amount or zero volume",
      missing_average:"Missing annual average", missing_totals:"Missing or unusable annual totals",
      different_periods:"Incomplete or non-comparable periods",
    },
    forecastSource:{
      manual:"Manual tariff", no_base:"Missing base tariff", no_match:"Manual · no match",
      missing_fee:"Manual · fee required", invalid_rate:"Manual · invalid price",
      stale:"Manual · old invoice", dated:"Manual · dated tariff",
      confirmed_bill:"Auto · confirmed invoice", estimated_bill:"Auto · estimated match",
    },
  },
};

// Translation keys when available, otherwise the native French / English entity suffixes.
const financial = {
  invoice_amount:"derniere_facture_ttc last_invoice_including_tax",
  invoice_date:"date_de_la_derniere_facture last_invoice_date",
  invoiced_year:"montant_facture_cette_annee amount_invoiced_this_year",
  invoiced_previous_year:"montant_facture_annee_precedente amount_invoiced_last_year",
  billed_volume:"dernier_volume_facture last_billed_volume",
  billed_index:"dernier_index_facture last_billed_index",
  billed_start:"debut_de_periode_facturee billing_period_start",
  billed_end:"fin_de_periode_facturee billing_period_end",
  billed_year:"volume_facture_cette_annee volume_billed_this_year",
  billed_previous_year:"volume_facture_annee_precedente volume_billed_last_year",
  billed_volume_delta:"ecart_releves_moins_volume_facture readings_minus_billed_volume",
  invoice_price:"prix_moyen_facture_ttc average_billed_price_including_tax",
  estimated_invoice_price:"prix_moyen_ttc_estime_abonnement_inclus estimated_average_price_including_tax_and_fixed_fee",
  estimated_variable_price:"prix_ttc_estime_hors_abonnement estimated_price_including_tax_excluding_fixed_fee",
  price_match:"fiabilite_du_prix_facture billed_price_reliability",
  forecast_price_source:"tarif_des_previsions_a_partir_de_demain forecast_pricing_from_tomorrow",
  billed_price_year:"prix_moyen_ttc_des_periodes_terminees_cette_annee average_price_including_tax_for_periods_ending_this_year",
  billed_price_previous_year:"prix_moyen_ttc_des_periodes_terminees_lannee_precedente average_price_including_tax_for_periods_ending_last_year",
  billed_price_change:"evolution_annuelle_du_prix_moyen_ttc_a_periodes_comparables evolution_annuelle_du_prix_moyen_ttc annual_change_in_average_price_including_tax_for_comparable_periods annual_change_in_average_price_including_tax",
  invoice_delta:"ecart_facture_moins_estimation invoice_minus_estimate",
  next_payment:"prochain_prelevement_prevu next_scheduled_payment",
  next_payment_date:"date_du_prochain_prelevement next_payment_date",
  usual_payment:"mensualite_habituelle usual_instalment",
  last_payment:"dernier_prelevement_paye last_confirmed_payment",
  last_payment_date:"date_du_dernier_prelevement_paye last_confirmed_payment_date",
  plan_active:"mensualisation_avec_echeances_a_venir plan_with_upcoming_instalments",
  plan_end:"fin_des_mensualites payment_plan_end",
  plan_count:"nombre_de_mensualites instalment_count",
  future_count:"mensualites_a_venir upcoming_instalments",
  plan_total:"total_des_mensualites payment_plan_total",
  plan_paid:"total_paye_confirme confirmed_payments_total",
  plan_future:"total_des_echeances_a_venir upcoming_payments_total",
  plan_progress:"progression_des_paiements payment_progress",
};
const suffixes = {
  ...financial,
  daily:"derniere_consommation_journaliere_publiee last_published_daily_consumption",
  weekly:"consommation_hebdomadaire weekly_consumption",
  monthly:"consommation_du_mois consumption_this_month",
  yearly:"consommation_de_lannee consumption_this_year",
  daily_cost:"cout_estime_du_dernier_jour_publie estimated_cost_for_the_last_published_day",
  weekly_cost:"cout_estime_de_la_semaine_du_dernier_releve estimated_cost_for_the_week_of_the_last_reading",
  monthly_cost:"cout_estime_du_mois estimated_cost_this_month",
  yearly_cost:"cout_estime_de_lannee estimated_cost_this_year",
  day_change:"evolution_journaliere daily_change",
  weekly_change:"evolution_hebdomadaire weekly_consumption_change",
  monthly_change:"evolution_mensuelle monthly_consumption_change",
  year_change:"evolution_annuelle_a_mois_comparables annual_change_for_comparable_months",
  previous_week:"consommation_semaine_precedente previous_week_consumption",
  forecast_month:"consommation_previsionnelle_du_mois projected_monthly_consumption",
  forecast_month_cost:"cout_previsionnel_du_mois projected_monthly_cost",
  forecast_year:"consommation_previsionnelle_de_lannee projected_annual_consumption",
  forecast_year_cost:"cout_previsionnel_de_lannee projected_annual_cost",
  month_delta:"ecart_mensuel monthly_discrepancy", year_delta:"ecart_annuel annual_discrepancy",
  consistency_problem:"anomalie_de_coherence data_inconsistency",
  high_usage:"surconsommation high_consumption", suspected_leak:"suspicion_de_fuite suspected_leak",
  away_usage:"surconsommation_pendant_les_vacances high_consumption_during_vacation",
  reading_overdue:"retard_excessif reading_overdue", index:"index_du_compteur meter_index",
  water_price:"prix_de_leau water_price", refresh:"actualiser_les_releves refresh_readings",
  last_sync:"derniere_synchronisation_reussie last_successful_synchronization",
  next_sync:"prochaine_synchronisation_prevue next_scheduled_synchronization",
  history_gaps:"journees_manquantes_dans_lhistorique journees_manquantes_dans_l_historique days_missing_from_history",
  max_day:"maximum_journalier_de_lannee highest_daily_consumption_this_year",
  min_day:"minimum_journalier_de_lannee lowest_daily_consumption_this_year",
  max_month:"maximum_mensuel_de_lannee highest_monthly_consumption_this_year",
  min_month:"minimum_mensuel_de_lannee lowest_monthly_consumption_this_year",
  previous_year:"consommation_de_lannee_precedente previous_year_consumption",
  average_weekday:"moyenne_du_lundi_au_vendredi monday_to_friday_average",
  average_weekend:"moyenne_du_week_end weekend_average",
  ...Object.fromEntries([7,30,90].map(n=>[`average_${n}d`,`moyenne_journaliere_sur_${n}_jours ${n}_day_rolling_daily_average ${n}_day_daily_average`])),
};
const suffixKey = new Map(Object.entries(suffixes).flatMap(([k,v])=>v.split(" ").map(s=>[s,k])));
const priceKeys = ["price_match","estimated_invoice_price","estimated_variable_price","forecast_price_source"];
const annualPriceKeys = ["billed_price_year","billed_price_previous_year","billed_price_change"];
const escape = s => String(s ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const number = v => v == null || String(v).trim()==="" || !Number.isFinite(+v) ? null : +v;
const pad = n => String(n).padStart(2,"0");
const shift = (d,n) => new Date(Date.parse(d+"T12:00:00Z")+86400000*n).toISOString().slice(0,10);
const language = h => (h?.locale?.language || h?.language || "fr").startsWith("fr") ? "fr" : "en";
const paths = {
  refresh:"M20 5v6h-6 M4 13a8 8 0 0 0 14 4M20 11A8 8 0 0 0 6 6",
  "information-outline":"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v5M12 7.5v.1",
  "check-circle-outline":"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M7 12l3.5 3.5L17 9",
  "alert-circle-outline":"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 7v6M12 16.5v.1",
  "help-circle-outline":"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 10a3 3 0 1 1 4 2.8q-1 .4-1 1.5M12 17v.1",
  "chevron-down":"M6 9l6 6 6-6",
  "chevron-left":"M15 6l-6 6 6 6",
  "chevron-right":"M9 6l6 6-6 6",
  shrink:"M7 4l5 5 5-5M7 20l5-5 5 5",
  expand:"M7 9l5-5 5 5M7 15l5 5 5-5",
  calendar:"M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2M7 3v4m10-4v4M3 10h18M8 15h.1m4 0h.1m4 0h.1",
};
const icon = name => `<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`;
const logo = `<svg viewBox="0 0 36 36" width="36" height="36" aria-hidden="true">
  <path d="M5 16C11 16 15 10 18 5Q22 11 25 13M4 22C13 23 20 12 30 18M6 28C16 30 21 18 31 24M15 32Q24 26 28 29" fill="none" stroke="currentColor" stroke-width="3.1" stroke-linecap="round"/></svg>`;
function belongsToMeter(entity,key,id) {
  if (entity?.platform && entity.platform!=="veolia_compteur") return false;
  // Never infer a service target or financial account from its display name alone.
  if (key==="refresh") return id.startsWith("button.") && !!entity?.device_id;
  if (Object.hasOwn(financial,key)) return !!entity?.device_id;
  return true;
}

function activeMeters(states,cache) {
  // A registered meter can disappear or return without a registry update.
  const active=ids=>!!(states[ids.daily] || states[ids.index]);
  if (cache.groups) {
    let unchanged=true;
    for (const [sub,ids] of cache.all) {
      if (active(ids)!==cache.groups.has(sub)) { unchanged=false; break; }
    }
    if (unchanged) return cache.groups;
  }
  cache.groups=new Map([...cache.all].filter(([,ids])=>active(ids)));
  return cache.groups;
}

function meters(h,cache={}) {
  const sameRegistry=cache.all && cache.registry===h.entities;
  if (sameRegistry && cache.indexed) return activeMeters(h.states,cache);

  // Fall back to name discovery when the registry is absent or still loading.
  const names=Object.keys(h.states).filter(id=>id.includes("veolia_compteur_"));
  const signature=names.join("|");
  if (sameRegistry && cache.signature===signature) return activeMeters(h.states,cache);
  const registered=Object.keys(h.entities || {});
  const candidates = new Map(), parsedKeys = new Map();
  for (const id of new Set([...names,...registered.filter(id=>id.includes("veolia_compteur_"))])) {
    const tail = id.split("veolia_compteur_").pop();
    const k = h.entities?.[id]?.translation_key;
    let key = Object.hasOwn(suffixes,k) ? k : null;
    let sub;
    for (let i=tail.indexOf("_"); i>0; i=tail.indexOf("_",i+1)) {
      const match = suffixKey.get(tail.slice(i+1));
      if (match) { sub=tail.slice(0,i); key ||= match; break; }
    }
    if (!key || !belongsToMeter(h.entities?.[id],key,id)) continue;
    parsedKeys.set(id,key);
    sub ||= tail.split("_")[0];
    const owner = h.entities?.[id]?.device_id;
    if (!candidates.has(sub)) candidates.set(sub,new Map());
    const devices = candidates.get(sub);
    if (!devices.has(owner)) devices.set(owner,{});
    const ids = devices.get(owner);
    // Without a registry, duplicate suffixes cannot safely identify a sensor.
    ids[key]=Object.hasOwn(ids,key)?null:id;
  }
  const groups = new Map(), owners = new Map();
  for (const [sub,devices] of candidates) {
    // A matching pair outranks one renamed anchor. Never break ties by arrival order.
    const anchors = [...devices].filter(([,ids])=>ids.daily || ids.index);
    const pairs = anchors.filter(([,ids])=>ids.daily && ids.index);
    const matches = pairs.length ? pairs : anchors;
    if (matches.length!==1) continue;
    const [owner,ids] = matches[0];
    if (owner) {
      if (owners.has(owner)) {
        // A single device cannot represent two different subscriptions.
        groups.delete(owners.get(owner));
        owners.set(owner,null);
        continue;
      }
      owners.set(owner,sub);
    }
    groups.set(sub,ids);
  }
  // Recover renamed entities only within the resolved device.
  for (const id of registered) {
    const entity = h.entities[id];
    const ids = groups.get(owners.get(entity.device_id));
    const key = parsedKeys.get(id) || entity.translation_key;
    if (ids && Object.hasOwn(suffixes,key) && belongsToMeter(entity,key,id) && !Object.hasOwn(ids,key)) {
      ids[key]=id;
    }
  }
  const indexed=groups.size>0 && names.every(id=>h.entities?.[id]);
  Object.assign(cache,{signature,registry:h.entities,indexed,all:groups,groups:null});
  return activeMeters(h.states,cache);
}

function droplet(ratio) {
  const y = 110 - Math.min(1,Math.max(0,ratio ?? 0))*104;
  return `<svg class="drop" viewBox="0 0 128 126" aria-hidden="true">
    <defs>
      <path id="shape" d="M64 5C54 23 24 53 24 72a40 40 0 0 0 80 0C104 53 74 23 64 5Z"/>
      <clipPath id="inside"><use href="#shape"/></clipPath>
      <linearGradient id="glass" x2=".8" y2="1"><stop stop-color="#b9ffff" stop-opacity=".46"/><stop offset=".48" stop-color="#62ddff" stop-opacity=".06"/><stop offset="1" stop-color="#009aff" stop-opacity=".43"/></linearGradient>
      <linearGradient id="water" gradientUnits="userSpaceOnUse" x2="0" y2="${Math.max(12,112-y)}"><stop stop-color="#5effea"/><stop offset=".4" stop-color="#0fc8e3"/><stop offset="1" stop-color="#1459de"/></linearGradient>
      <linearGradient id="rim" x2=".6" y2="1"><stop stop-color="#d1fffc"/><stop offset=".7" stop-color="#62e8ff"/><stop offset="1" stop-color="#407bff"/></linearGradient>
    </defs>
    <g stroke="currentColor" fill="none"><ellipse cx="64" cy="111" rx="57" ry="11" opacity=".16"/><ellipse cx="64" cy="111" rx="43" ry="7" opacity=".32"/></g>
    <use href="#shape" fill="url(#glass)"/>
    ${ratio==null?"":`<g clip-path="url(#inside)"><g transform="translate(0 ${y})">
      <path class="swell back" fill="#33e6ff" opacity=".48" d="M0 0q16 -12 32 0t32 0t32 0t32 0t32 0t32 0t32 0v125H0Z"/>
      <path class="swell" fill="url(#water)" stroke="#9dfff4" stroke-width="1" d="M0 0q16 8 32 0t32 0t32 0t32 0t32 0t32 0t32 0L224 118H0Z" style="transform-box:fill-box"/>
    </g></g>`}
    <use href="#shape" fill="none" stroke="url(#rim)" stroke-width="1.8"/>
    <path d="M34 65Q37 54 51 37" stroke="#fff" opacity=".75" stroke-linecap="round" stroke-width="4" fill="none"/>
    <path d="M92 84Q85 100 69 102" stroke="#cdffff" stroke-linecap="round" stroke-width="2.5" opacity=".52" fill="none"/>
  </svg>`;
}

const css = `
:host{display:block;min-width:0;container-type:inline-size}
*{box-sizing:border-box}
ha-card{--bg:#08182c;--fg:#f2fbff;--muted:#a2bad1;--accent:#65f3dc;--sky:#64cdff;--line:#b8dafa20;
 --panel:#95caff0c;--tab:#010e204f;--selected:#163d50;--warn:#ffd28a;--danger:#ff9396;--ink:#071e2e;
 display:block;position:relative;overflow:hidden;isolation:isolate;border-radius:26px;
 color:var(--fg);font:500 14px/1.35 var(--ha-font-family-body,system-ui,sans-serif);
 font-variant-numeric:tabular-nums;background:radial-gradient(ellipse 75% 290px at 94% 16%,#08607a77,transparent),linear-gradient(145deg,#102c48,transparent 58%),var(--bg);
 border:1px solid var(--line);padding:clamp(14px,5cqw,24px);
 box-shadow:inset 0 1px #ffffff12,0 12px 30px #00162720}
ha-card.light{--bg:#fbfdff;--fg:#0b2942;--muted:#47647c;--accent:#00786f;--sky:#036fa9;--line:#18528222;
 --panel:#0055aa07;--tab:#2049780e;--selected:#fff;--warn:#985104;--danger:#b52f45;--ink:#fff;
 background:radial-gradient(ellipse 75% 285px at 98% 17%,#93f1ef66,transparent),linear-gradient(150deg,#edf7ff,transparent 58%),var(--bg)}
ha-card.native{--bg:var(--card-background-color,#fff);--fg:var(--primary-text-color,#141414);--muted:var(--secondary-text-color,#5e5e5e);
 --sky:var(--primary-color,#009ac7);--line:var(--divider-color,#0000001f);--selected:var(--bg);
 --accent:color-mix(in srgb,var(--sky) 62%,var(--fg));--panel:color-mix(in srgb,var(--fg) 4%,transparent);--tab:color-mix(in srgb,var(--fg) 7%,transparent);
 background:var(--ha-card-background,var(--bg));border:var(--ha-card-border-width,1px) solid var(--ha-card-border-color,var(--line));
 border-radius:var(--ha-card-border-radius,12px);box-shadow:var(--ha-card-box-shadow,none)}
.native .stream{display:none}
.native .good,.native .brand,.native .until{background:color-mix(in srgb,var(--sky) 11%,transparent)}
.native .track i{background:var(--sky)}
button,summary{appearance:none;cursor:pointer;background:none;color:inherit;border:0;padding:0;font:inherit;touch-action:manipulation}
button:disabled{opacity:.5;cursor:default}
button:focus-visible,summary:focus-visible{outline:2px solid var(--sky);outline-offset:2px}
button:hover:not(:disabled),summary:hover{color:var(--accent)}
.icon{width:18px;height:18px;vertical-align:middle;flex-shrink:0}
.row,header,summary,.tabs,.switch,.chip,.status{display:flex;align-items:center;gap:8px}
.row,header,summary{justify-content:space-between}
.brand{border-radius:15px;background:#25e5d115;color:var(--accent);width:45px;height:45px;display:grid;place-items:center}
.name{flex:1;min-width:0;margin-left:3px}
.name b{display:block;font-size:19px;letter-spacing:-.6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.small,small{color:var(--muted);font-size:13px}
.cap{color:var(--muted);font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:1px}
.round{border-radius:50%;height:38px;width:38px;background:var(--panel);border:1px solid var(--line)}
.round .icon{width:21px;height:21px}
.tabs,.switch{gap:2px;background:var(--tab);padding:4px;border-radius:14px}
.tabs{margin-top:18px}
.alarm{display:flex;align-items:center;gap:11px;width:100%;margin-top:12px;padding:11px 14px;border-radius:14px;text-align:left;background:var(--danger);color:var(--ink)}
button.alarm:hover:not(:disabled){color:var(--ink)}
.alarm span{flex:1;min-width:0}.alarm b{display:block;font-size:15px}.alarm small{color:inherit}
.alarm .icon:first-child{width:24px;height:24px}
.tabs.finance-tabs button{flex:1 1 auto;padding-inline:2px}
.finance{margin-top:16px;overflow-wrap:anywhere}
.finance section,.finance button,.finance .row>*{min-width:0}
.panel{border-radius:18px;background:var(--panel);border:1px solid var(--line);padding:3px clamp(10px,3.4cqw,17px);margin-top:10px}
.panel>details{border:0;margin:0;padding:0}
.panel>details>summary{min-height:44px;font-size:14px;font-weight:600;color:var(--fg)}
.panel>details>summary span{flex:1;min-width:0}
.panel>details>summary .badge{margin-left:4px}
.panel>details>summary b{font-size:16px;white-space:nowrap}
.panel>details>summary small{font-weight:500}
.panel>details[open]>summary .closed{display:none}
.panel .body{padding-bottom:10px}
.finance .debit{display:block;width:100%;text-align:left}
.finance .debit{position:relative;padding:6px 1px 18px}
.finance .debit .stream{inset:0;width:100%;opacity:.2;mask-image:linear-gradient(90deg,transparent 12%,black 78%)}
.finance .debit .row{flex-wrap:wrap;margin:5px 0}
.finance .debit strong{font-size:clamp(34px,11cqw,47px);letter-spacing:-.055em;line-height:1.15}
.finance .debit em{font-size:.64em;font-style:normal;color:var(--accent)}
.finance .debit time{font-size:13px;color:var(--muted)}
.finance .until{display:flex;align-items:center;gap:5px;color:var(--accent);background:#22dec414;border-radius:20px;padding:6px 9px;font-size:13px;font-weight:650}
.finance .until .icon{width:16px;height:16px}
.finance .track{margin:9px 0 7px;height:7px}
.finance .progress{margin-top:10px;font-size:13px;text-align:left;width:100%}
.finance .percent{font-weight:700;color:var(--accent);white-space:nowrap;flex-shrink:0}
.finance .metric{font-size:13px;border-bottom:0;padding:6px 0}
.finance .metric span{color:var(--muted)}
.finance .metric b{flex-shrink:0;max-width:60%}
.finance .pending{color:var(--warn);font-size:13px;padding:6px 0}
.finance .counts{font-size:13px;color:var(--muted);flex-wrap:wrap;gap:4px}
.finance .steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(24px,1fr));margin:3px 0}
.steps button{display:grid;place-items:center;min-height:34px;border-radius:10px}
.steps i{display:grid;place-content:center;width:15px;height:15px;border-radius:50%;border:1.5px solid var(--muted);color:var(--muted);font:700 11px/1 system-ui}
.steps .paid i{background:var(--accent);border-color:var(--accent);color:var(--ink)}
.steps .unconfirmed i{background:var(--warn);color:var(--ink);border-color:var(--warn)}
.steps .excluded i{border-style:dashed}
.steps .next i{border:2px solid var(--sky);color:var(--sky);box-shadow:0 0 0 3px #259afe27}
.steps button[aria-pressed=true],.steps button:hover{background:var(--line)}
.finance output:not([hidden]){display:block;border-radius:9px;padding:8px;background:var(--tab);font-size:13px;text-align:center;margin-bottom:6px}
.finance .body details{margin-top:8px;padding-top:6px}
.finance .body summary{min-height:32px;font-size:13px}
.finance .due{display:grid;grid-template-columns:1fr auto auto;gap:6px;align-items:center;font-size:13px;padding:8px 0;border-top:1px solid var(--line)}
.finance .due b{text-align:right}
.finance .due time{color:var(--muted)}
.finance .due .badge{font-size:12px;padding:4px 6px}
.panel>.note{margin:8px 0 2px}
.finance .help small,.finance .note{display:block;line-height:1.45;margin-top:6px;font-size:13px}
.finance .comparison{display:grid;grid-template-columns:auto minmax(24px,1fr) minmax(30%,auto);column-gap:10px;margin-top:12px;font-size:13px}
.finance .comparison .row{grid-column:1/-1;margin-bottom:4px}
.finance .comparison .basis{margin-top:5px;font-size:13px;color:var(--muted);flex-wrap:wrap;gap:4px}
.finance .change{color:var(--sky);font-weight:650;white-space:nowrap}
.finance .bar{display:grid;grid-column:1/-1;grid-template-columns:subgrid;align-items:center;min-height:28px;font-size:13px;text-align:right}
.finance .bar span{color:var(--muted)}
.finance .bar .track{margin:0;height:8px}
.finance .bar+.bar .track i{background:var(--sky);opacity:.45}
.finance .annual-prices>b{display:block;margin-bottom:2px}
.finance .price-status{flex-wrap:wrap;align-items:flex-start;row-gap:3px}
.finance .price-status>span{min-width:0;flex:1 1 110px}
.finance .price-status>b{white-space:normal;text-align:right}
.finance .price-metric{align-items:flex-start;row-gap:4px}
.finance .metric span.priceLabel{min-width:0;flex:1}
.finance .priceMeta{display:flex;flex-wrap:wrap;align-items:center;gap:3px 6px;margin-top:4px}
.finance .metric .priceMeta .badge{white-space:normal;max-width:100%;text-align:left}
.finance .metric .priceMeta .badge.good{color:var(--accent)}
.finance .metric .priceMeta .badge.warn{color:var(--warn)}
.finance .metric .priceMeta .badge.unknown{color:var(--muted)}
.finance .metric .priceMeta .priceReason{font-size:13px;line-height:1.35}
.finance .annual-prices{margin-top:13px;padding-top:11px;border-top:1px solid var(--line)}
.finance .notice{font-size:13px;padding:12px 0;color:var(--muted)}
.compact .finance .debit{padding-bottom:10px}
.compact .finance .progress{margin-top:6px}
@container (min-width:670px){
 ha-card:not(.compact) .finance{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:0 22px}
 ha-card:not(.compact) .finance .billing{margin-top:0}
 ha-card:not(.compact) .finance .annual{grid-column:1/-1}
 .finance .annual .body{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:24px;align-content:start}
 .finance .annual .note,.finance .annual-prices{grid-column:1/-1}
 .finance .annual-prices{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px 20px}
 .finance .annual-prices>b{grid-column:1/-1}
 .finance .annual-prices .metric{flex-wrap:wrap}
 .finance .annual-prices .metric b{max-width:100%}
}
@container (max-width:365px) or (670px <= width <= 760px){
 .finance .due{grid-template-columns:1fr auto;gap:3px}.finance .due .badge{grid-row:2;justify-self:start}
 .finance .due b{grid-column:2;grid-row:1 / 3}
 .finance .until{font-size:12px;padding:5px 7px}
}
@container (max-width:310px){
 .finance-tabs{flex-wrap:wrap}.tabs.finance-tabs button:last-child{flex-basis:100%}
}
.tabs button,.switch button{flex:1;color:var(--muted);font-weight:600;min-height:34px;font-size:14px;border-radius:11px}
.tabs button[aria-pressed=true],.switch button[aria-pressed=true]{color:var(--accent);background:var(--selected);box-shadow:0 2px 6px #00172622,inset 0 0 0 1px var(--line)}
.switch{padding:3px;border-radius:11px}
.switch button{min-width:33px;min-height:30px;font-size:13px;border-radius:8px}
.period{display:flex;align-items:center;gap:10px;margin-top:12px}
.when{flex:1;min-width:0;color:var(--muted);font-weight:600;font-size:14px;line-height:1.25;text-wrap:balance}
.hero{position:relative;padding:8px 0 12px;gap:0}
.stream{position:absolute;inset:0 -10%;width:120%;height:100%;pointer-events:none;color:var(--sky);opacity:.2;z-index:-1}
.reading{min-width:0;flex:1;position:relative}
.steppers{display:flex;gap:4px}
.steppers button{display:grid;place-items:center;width:30px;height:30px;border-radius:10px;background:var(--panel);border:1px solid var(--line)}
.steppers .icon{width:16px;height:16px}
.delta.now{color:var(--accent);font-weight:600}
.now .icon{width:15px;height:15px}
.value{font-size:clamp(38px,13cqw,61px);letter-spacing:-.065em;font-weight:650;line-height:1.16;white-space:nowrap;margin:5px 0}
.value.wide{font-size:clamp(23px,8cqw,44px)}
.value.long{font-size:clamp(28px,10cqw,52px)}
.value span{color:var(--accent);font-size:.46em;letter-spacing:-.04em}
.secondary{font-size:17px;font-weight:550;letter-spacing:-.4px}
.delta{margin-top:10px;display:flex;gap:6px;align-items:center;flex-wrap:wrap;font-size:13px;color:var(--muted)}
.badge,.chip{font-size:13px;padding:4px 8px;border-radius:30px;font-weight:600;white-space:nowrap}
.good{color:var(--accent);background:#22dec414}
.bad{color:var(--danger);background:#f64b6615}
.warn{color:var(--warn);background:#ffb93012}
.unknown{color:var(--muted);background:var(--panel)}
.gauge{width:37%;text-align:center;max-width:180px;color:var(--accent);position:relative}
.drop{width:100%;max-width:128px;display:block;margin:auto;filter:drop-shadow(0 6px 11px #13cde43b)}
.gauge small{display:block;font-size:12px;line-height:1.2}
.gauge b{font-size:15px;letter-spacing:-.35px}
@keyframes tide{to{transform:translateX(-64px)}}
.swell{animation:tide 6s linear infinite}.back{animation:tide 4s linear infinite reverse}
.overview .panel{margin:0}
.plot{display:flex;position:relative;height:168px;margin:18px 0 0;padding-left:40px}
.axis{position:absolute;inset:-8px auto 15px 0;display:flex;flex-direction:column;justify-content:space-between;font-size:12px;line-height:16px;color:var(--muted)}
.mean{position:absolute;left:40px;right:0;bottom:calc(23px + (100% - 23px)*var(--ratio));border-top:2px solid var(--warn);opacity:.8}
.meanKey{display:inline-block;width:16px;margin-right:6px;border-top:2px solid var(--warn);vertical-align:middle}
.limit{position:absolute;left:40px;right:0;bottom:calc(23px + (100% - 23px)*var(--ratio));border-top:2px dashed var(--danger);opacity:.85;z-index:2;pointer-events:none}
.limitKey{display:inline-block;width:16px;margin-right:6px;border-top:2px dashed var(--danger);vertical-align:middle}
.trendKey{display:inline-block;width:16px;margin-right:6px;border-top:2px dashed;vertical-align:middle}
.key{display:inline-block;margin-inline:7px}
.grid{position:absolute;inset:0 0 23px 40px;pointer-events:none;border-block:1px dashed var(--line)}
.grid:before{content:'';position:absolute;inset:50% 0 auto;border-top:1px dashed var(--line)}
.col{flex:1;min-width:0;position:relative;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;z-index:1}
.col span{display:block;color:var(--muted);font-size:12px;height:23px;line-height:30px}
.col em{position:absolute;bottom:calc(100% + 3px);left:50%;transform:translateX(-50%);z-index:4;font:600 12px/1 var(--ha-font-family-body,system-ui,sans-serif);color:var(--fg);-webkit-text-stroke:4px var(--bg);paint-order:stroke}
.col i{position:relative;flex-shrink:0;height:calc((100% - 23px)*var(--ratio,0));width:51%;max-width:26px;min-height:3px;border-radius:7px 7px 3px 3px;display:block;
 background:linear-gradient(0deg,#2382ef66,#45ccffba);box-shadow:inset 0 1px #c5f8ff66}
.light .col i{background:linear-gradient(0deg,#449ff266,#128acc)}
.plot:not(:has(.picked)) .col.hot i,.col:hover:not(:disabled) i,.col:focus-visible i,.col.picked i{background:linear-gradient(0deg,#00a9cd, #66ffe2);box-shadow:0 0 17px #25eacf25}
.plot:not(:has(.picked)) .col.hot span,.col.picked span{color:var(--accent);font-weight:700}
.native .col i{background:color-mix(in srgb,var(--sky) 45%,transparent);box-shadow:none}
.native .plot:not(:has(.picked)) .col.hot i,.native .col:hover:not(:disabled) i,.native .col:focus-visible i,.native .col.picked i{background:var(--sky);box-shadow:none}
.col{-webkit-tap-highlight-color:transparent}
.plot .col.col i.over{background:linear-gradient(0deg,color-mix(in srgb,var(--danger) 55%,transparent),var(--danger))}
.col i.na{height:10px;border:1px dashed var(--warn);background:transparent;box-shadow:none}
.col i.incomplete{min-height:9px;background:repeating-linear-gradient(135deg,var(--warn) 0 2px,transparent 2px 5px);box-shadow:none}
.chartNote .gapKey{display:inline-block;color:var(--warn);margin-inline:5px}
.syncNotice{font-size:13px;line-height:1.45;padding:8px 11px;border-radius:12px;margin:10px 0 0}
.syncInfo{padding:10px 0 0}
.syncInfo button{display:flex;justify-content:space-between;align-items:baseline;gap:8px;width:100%;padding:5px 0;text-align:left;font-size:13px;color:var(--muted)}
.syncInfo b{color:var(--fg);text-align:right}
.syncInfo small{display:block;line-height:1.5}
.col i.zero{height:3px;background:var(--sky)}
.col i.future{height:3px;background:transparent;box-shadow:none}
.plot.dense i{width:66%}.dense .col span{white-space:nowrap}
.trend{position:absolute;inset:0 0 23px 40px;width:calc(100% - 40px);height:calc(100% - 23px);pointer-events:none;z-index:2;overflow:visible}
.tip{pointer-events:none;position:absolute;bottom:calc(100% + 5px);z-index:3;transform:translateX(-50%);width:max-content;max-width:100%;white-space:pre-line;overflow-wrap:anywhere;text-align:center;background:var(--fg);color:var(--bg);font-size:12px;font-weight:650;border-radius:9px;padding:6px 9px;box-shadow:0 4px 12px #0002}
.tip[data-hint]{pointer-events:auto;cursor:pointer}
.tip[data-hint]:after{content:attr(data-hint) " ›";display:block;margin-top:2px;text-decoration:underline;text-underline-offset:2px}
.chartNote{margin-top:6px;text-align:center;color:var(--muted);font-size:12px}
.empty{color:var(--muted);padding:27px 0;text-align:center}.empty button{display:block;color:var(--accent);margin:10px auto 0}
.empty.wait{display:grid;place-items:center;min-height:210px;padding:0}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:2px 0 10px}
.pair>button{text-align:left;min-width:0}
.pair>button+button{border-left:1px solid var(--line);padding-left:16px}
.alone{margin:0 0 8px}
.alone>button{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 10px;width:100%;text-align:left}
.alone .small{flex:1}
.alone strong{font-size:clamp(16px,5cqw,20px);font-weight:620;color:var(--accent)}
.pair strong{display:block;font-size:clamp(16px,5cqw,22px);font-weight:620;letter-spacing:-.55px;margin:4px 0 0}
.pair .estimate strong{color:var(--accent)}
.track{height:6px;border-radius:12px;overflow:hidden;background:var(--line)}
.track i{display:block;height:100%;background:linear-gradient(90deg,#238dfa,#44e9d1);border-radius:inherit}
.status{flex-wrap:wrap;gap:6px;margin-top:16px}
.chip{gap:5px;flex-grow:1;justify-content:center;min-height:31px;font-size:13px}
.chip .icon{width:15px;height:15px}
.issue{margin-top:8px;width:100%;border-radius:12px;justify-content:flex-start;padding:8px 10px;display:flex;align-items:center;gap:7px;text-align:left;font-size:13px}
.issue b{margin-left:auto;white-space:nowrap}
details{margin-top:15px;border-top:1px solid var(--line);padding-top:12px}
summary{list-style:none;font-size:13px;color:var(--muted);font-weight:550}
summary::-webkit-details-marker{display:none}
details[open]>summary .icon{transform:rotate(180deg)}
.metric{width:100%;font-size:13px;border-bottom:1px solid var(--line);padding:10px 0;text-align:left}
.metric small{display:block;margin-top:1px}
.metric b{text-align:right}
ha-card.compact{padding:12px clamp(12px,4cqw,16px)}
.compact .brand{width:36px;height:36px;border-radius:12px}
.compact .name b{font-size:17px;line-height:1.2}.compact .name .small{font-size:12px;line-height:1.3}
.compact .round{width:32px;height:32px}.compact .round .icon{width:18px;height:18px}
.compact .tabs,.compact .period{margin-top:8px}
.compact .tabs{padding:3px}.compact .tabs button{min-height:28px;font-size:13px}
.compact .switch{padding:2px}.compact .switch button{min-height:26px}
.compact .steppers button{width:28px;height:28px}
.compact .overview{display:flex;align-items:flex-end;gap:12px;margin:6px 0 0}
.compact .hero{flex:1;min-width:0;padding:0}
.compact .reading{display:flex;flex-wrap:wrap;align-items:center;column-gap:8px}
.compact .reading>.small{flex:0 0 100%}
.compact .value{flex:0 0 100%;text-align:left;margin:0;line-height:44px;font-size:clamp(34px,11cqw,42px)}
.compact .value.long{font-size:clamp(27px,8.8cqw,36px)}.compact .value.wide{font-size:clamp(21px,6.8cqw,29px)}
.compact .secondary{font-size:15px}
.compact .delta{margin:0;min-height:28px;font-size:12px;white-space:nowrap}
.compact .badge{font-size:12px;padding:3px 7px}
.compact .issue{margin-top:6px;padding:4px 10px}
.compact .chart{flex:none;width:44%}
.compact .plot{height:72px;margin:0;padding:0}
.compact .plot.dense .col:not(.hot):not(.picked) span{visibility:hidden}
.compact .plot.dense:not(:has(.hot)) .col:nth-of-type(10n) span,.compact .plot.dense:not(:has(.hot)) .col:nth-of-type(1) span{visibility:visible}
.compact .limit,.compact .axis,.compact .mean,.compact .col em,.compact .grid,.compact .trend,.compact .chartNote{display:none}
.compact .empty{padding:0;font-size:13px}.compact .empty.wait{min-height:72px}
.compact .status{margin-top:8px}
@media (pointer:coarse){
 .tabs button,.switch button,.round,.finance .body summary,.chip,.delta,.secondary button,.finance button.metric,.finance .bar,.finance .progress,.steps button,.syncInfo button,.issue{min-height:40px}
 .alone>button{min-height:40px}.delta{margin-top:0}.hero{padding:4px 0 8px}
 .compact .round,.compact .steppers button{width:40px;height:40px}
 .compact .tabs button,.compact .switch button{min-height:40px}
 .compact .delta,.compact .secondary button{min-height:32px}.finance .progress{margin-top:2px}.syncInfo button{align-items:center}
 .switch button{min-width:40px}
 .steppers button{width:40px;height:40px}
 .plot{touch-action:pan-y pinch-zoom}
}
@container (max-width:350px){
 .tabs button,.chip{font-size:12px}.tabs{margin-top:12px}
 .cap{letter-spacing:.8px}.period{flex-wrap:wrap;gap:4px 10px;justify-content:space-between}.when{order:-1;flex:1 0 100%}.pair{gap:8px}.pair>button+button{padding-left:9px}
 .name b{font-size:17px}.brand{width:39px;height:39px}.status{gap:4px}
 .delta{gap:4px;font-size:12px}.issue{font-size:12px}
}
@container (min-width:560px){
 .overview{display:grid;grid-template-columns: .95fr 1.15fr;align-items:center;gap:20px;margin-top:10px}
 .overview:has(.chart>details:not([open])){grid-template-columns:1fr;gap:8px}
 .value{font-size:clamp(38px,7cqw,61px)}.value.long{font-size:clamp(27px,5cqw,46px)}.value.wide{font-size:clamp(23px,4cqw,36px)}
 .status .chip{flex-grow:0;padding-inline:16px}.pair{margin-top:12px}
}
@keyframes spin{to{transform:rotate(360deg)}}
.refresh.busy .icon{animation:spin 1s linear infinite}
.dense .col.weekend::after{content:'';position:absolute;bottom:2px;width:3px;height:3px;border-radius:50%;background:var(--muted);opacity:.55}
.compact .col.weekend::after{display:none}
@media(prefers-reduced-motion:reduce){.swell,.back,.refresh.busy .icon{animation:none}}
`;

const calendar = zone => new Intl.DateTimeFormat("sv-SE",{timeZone:zone,year:"numeric",month:"2-digit",day:"2-digit"});
// A round top for the chart, so that its middle line is easy to read as well.
const scaleTop = peak => {
  const unit=10**Math.floor(Math.log10(peak));
  return [1,1.2,1.5,2,2.5,3,4,5,6,8,10].find(n=>n*unit>=peak*(1-1e-9))*unit;
};
const ratioOf = (amount,total) => amount==null || !(total>0) ? null : amount/total;
const asVolume = (amount,unit) => amount==null ? null : unit==="L" ? amount*1000 : amount;
const when = (d,lang,options) => d ? new Date(d+"T12:00:00Z").toLocaleDateString(lang,{timeZone:"UTC", ...options}) : "—";
const fmt = (n,lang,precision=0) => n==null ? "—" : n.toLocaleString(lang,{minimumFractionDigits:precision,maximumFractionDigits:precision});
const amount = (n,unit,lang) => n==null ? "—" : `${fmt(n,lang,unit==="€"?2:unit==="m³"?3:0)} ${unit}`;
const validDay = d => typeof d==="string" && /^\d{4}-\d{2}-\d{2}$/.test(d)
  && Number.isFinite(Date.parse(d)) && new Date(d).toISOString().slice(0,10)===d;
// First and last calendar day of the day, week, month or year holding a date.
// The element that scrolls around the card: the page itself, unless a panel or dialog does.
const scroller = node => {
  while ((node=node.assignedSlot || node.parentNode || node.host)) {
    if (node instanceof Element && node.scrollHeight>node.clientHeight && node!==document.body
      && /auto|scroll/.test(getComputedStyle(node).overflowY)) return node;
  }
  return document.scrollingElement;
};
const lastYear = day => `${day.slice(0,4)-1}${day.slice(4)}`;
const span = (day,tab) => {
  if (tab===0) return [day,day];
  if (tab===1) {
    const monday=shift(day,-((new Date(day+"T12:00:00Z").getUTCDay()+6)%7));
    return [monday,shift(monday,6)];
  }
  if (tab===3) return [day.slice(0,4)+"-01-01",day.slice(0,4)+"-12-31"];
  const last=new Date(Date.UTC(+day.slice(0,4),+day.slice(5,7),0)).getUTCDate();
  return [day.slice(0,7)+"-01",`${day.slice(0,7)}-${last}`];
};
const shortDate = (d,lang) => validDay(d)?when(d,lang,{day:"numeric",month:"short",year:"numeric"}):"—";
const billedVolume = (v,lang) => v==null?"—":`${v.toLocaleString(lang,{maximumFractionDigits:3})} m³`;
const unitPrice = (n,lang) => n==null ? "—" : `${fmt(n,lang,4)} €/m³`;

function paymentPlan(rows,today) {
  // An absent or incomplete schedule is not evidence that there are no payments.
  if (!Array.isArray(rows) || rows.length>72 || rows.some((r,i)=>
    !validDay(r?.date) || (i && rows[i-1].date>=r.date) || !Number.isFinite(r.amount) || r.amount<0
  )) return null;
  const items=rows.map(({date,amount,status})=>({
    date,amount,status:status==="paid" || status==="excluded" ? status :
      status==="upcoming" && date>=today ? "upcoming" : "unconfirmed",
  }));
  const active=items.filter(r=>r.status!=="excluded");
  const paid=active.filter(r=>r.status==="paid");
  const future=active.filter(r=>r.status==="upcoming");
  const pending=active.filter(r=>r.status==="unconfirmed");
  const sum=list=>list.reduce((cents,r)=>cents+Math.round(r.amount*100),0)/100;
  return {items,count:active.length,paid:paid.length,future:future.length,next:future[0],
    pending:pending.length,pendingAmount:sum(pending),futureAmount:sum(future)};
}
const keys = ["daily","weekly","monthly","yearly"];
// Normalize converted HA water states. Recorder and alert thresholds stay in litres.
const litresPerUnit = new Map([
  ["L",1],["m³",1000],["m3",1000],["gal",3.785411784],
  ["ft³",28.316846592],["CCF",2831.6846592],["MCF",28316.846592],
]);
const waterKeys = new Set([...keys,"index","previous_week","forecast_month","forecast_year"]);
const monthKeys = new Set(["monthly","monthly_cost","monthly_change","month_delta",
  "forecast_month","forecast_month_cost"]);
const yearKeys = new Set(["yearly","yearly_cost","year_change","year_delta",
  "forecast_year","forecast_year_cost"]);
const metrics = ["average_7d","average_30d","average_90d","average_weekday","average_weekend","max_day","min_day","max_month","min_month","previous_year"];

class VeoliaCard extends HTMLElement {
  static getConfigElement() { return document.createElement(TAG+"-editor"); }
  static getStubConfig() { return {type:"custom:"+TAG,period:"day",theme:"auto"}; }
  constructor() {
    super();
    this.attachShadow({mode:"open"});
    this.shadowRoot.innerHTML=`<style>${css}</style><ha-card></ha-card>`;
    this.root=this.shadowRoot.querySelector("ha-card");
    this.root.addEventListener("click",event=>this.keep(()=>this.action(event)));
    // Finances stay folded on phones and open on wide cards.
    this.resizeObserver=typeof ResizeObserver==="undefined"?null:new ResizeObserver(()=>{
      if (this.ids && this.tab===periods.length && this.wide!==this.isWide()) this.render();
    });
    for (const type of ["pointerover","focusin"]) {
      this.root.addEventListener(type,e=>{
        const col=e.target.closest(".col");
        if (!col) return;
        // A mouse already shows the detail on hover. A finger needs a first tap for it.
        if (type==="pointerover") this.armed=e.pointerType==="mouse" || col.classList.contains("picked");
        this.pick(col);
      });
    }
    this.root.addEventListener("pointermove",e=>{
      if (e.pointerType!=="touch" || !e.target.closest(".plot")) return;
      const col=this.shadowRoot.elementFromPoint(e.clientX,e.clientY)?.closest(".col");
      if (col) this.pick(col);
    });
    this.root.addEventListener("keydown",event=>{
      const tabBtn=event.target.closest(".tabs button");
      if (tabBtn && (event.key==="ArrowLeft" || event.key==="ArrowRight")) {
        event.preventDefault();
        const next=event.key==="ArrowLeft"?tabBtn.previousElementSibling:tabBtn.nextElementSibling;
        if (next?.matches("button")) next.focus();
        return;
      }
      const col=event.target.closest(".col");
      if (!col) return;
      if (event.key==="Escape") this.clearTip();
      if (event.key==="ArrowLeft" || event.key==="ArrowRight") {
        event.preventDefault();
        const next=event.key==="ArrowLeft"?col.previousElementSibling:col.nextElementSibling;
        if (next?.matches(".col")) next.focus();
      }
    });
  }
  setConfig(config) {
    if (this.cfg?.privacy!==config.privacy) {
      this.request=null;
      this.rows=null;
      this.historyError=false;
    }
    const reset = !this.cfg || config.period!==this.cfg.period || config.meter!==this.cfg.meter;
    if (reset) {
      this.tab=Math.max(0,tabs.indexOf(config.period));
      this.restoreFinance=false;
      this.past=null;
    }
    if (reset || this.cfg.unit!==config.unit) this.unit=units.includes(config.unit)?config.unit:null;
    this.cfg={...config};
    this.prefs=this.readPrefs();
    this.snapshot=null;
    if (this.h) this.update();
  }
  getCardSize() { return this.compact?5:14; }
  // Near the end of a page, a card that gets shorter makes the browser scroll back, and
  // everything moves under the pointer. Keep the missing height as empty space below the
  // card, and give it back once the user has scrolled up.
  keep(change) {
    const height=this.kept?0:this.getBoundingClientRect?.().height;
    if (!height) return change();
    this.kept=true;
    this.style.minHeight=height+"px";
    try { return change(); }
    finally {
      this.kept=false;
      this.release();
    }
  }
  release() {
    const card=this.root.getBoundingClientRect().height;
    const page=scroller(this);
    const below=Math.max(0,page.scrollHeight-page.clientHeight-page.scrollTop);
    // The page cannot scroll back further than its top.
    const spare=Math.min(this.getBoundingClientRect().height-card-below,page.scrollTop);
    this.style.minHeight=spare>0?card+spare+"px":"";
    this.onScroll ||= ()=>this.release();
    const listen=spare>0?"addEventListener":"removeEventListener";
    window[listen]("scroll",this.onScroll,{capture:true,passive:true});
  }
  isWide() { return !this.compact && this.clientWidth>=670; }
  // The layout and folded sections chosen on the card stay in this browser. The key
  // holds the configuration, so an edited card starts again from its own settings.
  get compact() { return this.prefs?.compact ?? !!this.cfg?.compact; }
  prefsKey() { return TAG+":"+JSON.stringify(this.cfg); }
  readPrefs() {
    try {
      const saved=JSON.parse(localStorage.getItem(this.prefsKey()));
      if (saved && typeof saved==="object") return {
        compact:typeof saved.compact==="boolean"?saved.compact:undefined,
        open:saved.open && typeof saved.open==="object"?saved.open:{},
      };
    } catch { /* Storage may be blocked. The choice then lasts until the page reloads. */ }
    return {open:{}};
  }
  savePrefs() {
    try { localStorage.setItem(this.prefsKey(),JSON.stringify(this.prefs)); } catch { /* As above. */ }
  }
  getGridOptions() { return {columns:12,rows:"auto",min_columns:6}; }
  connectedCallback() {
    this.resizeObserver?.observe(this);
    if (this.h && this.cfg) this.update();
  }
  disconnectedCallback() {
    this.resizeObserver?.disconnect();
    clearTimeout(this.timer);
    this.message="";
    this.busy=false;
    this.refreshToken=null;
    this.snapshot=null;
    this.past=null;
    this.deep=false;
    this.style.minHeight="";
    window.removeEventListener("scroll",this.onScroll,{capture:true});
  }
  set hass(value) {
    this.h=value;
    if (this.cfg && this.isConnected) this.update();
  }
  update() {
    const h=this.h;
    this.lang=language(h);
    this.t=labels[this.lang];
    const zone=h.config?.time_zone || Intl.DateTimeFormat().resolvedOptions().timeZone;
    if (this.zone!==zone) this.calendar=calendar(zone);
    this.zone=zone;
    this.today=this.calendar.format(Date.now());
    const dark=this.cfg.theme==="dark" || (this.cfg.theme!=="light" && (h.themes?.darkMode ?? matchMedia("(prefers-color-scheme:dark)").matches));
    this.groups=meters(h,this.meterCache ||= {});
    const sub=String(this.cfg.meter || (this.groups.size===1?[...this.groups.keys()][0]:""));
    if (this.sub!==sub) this.past=null;
    this.sub=sub;
    const ids=this.groups.get(this.sub);
    if (this.ids?.refresh!==ids?.refresh) {
      this.busy=false;
      this.refreshToken=null;
      this.message="";
    }
    this.ids=ids;
    const snapshot=[this.lang,dark,this.zone,this.today,this.sub,this.ids,this.groups.size,...Object.values(this.ids||{}).map(id=>h.states[id])];
    if (this.snapshot && snapshot.length===this.snapshot.length && snapshot.every((v,i)=>v===this.snapshot[i])) return;
    this.snapshot=snapshot;
    this.root.className=`${dark?"dark":"light"}${this.cfg.theme==="home-assistant"?" native":""}${this.compact?" compact":""}`;
    if (!this.ids) {
      this.request=null;
      this.rows=null;
      this.root.innerHTML=`<div class="empty">${this.groups.size?this.t.choose:this.t.none}</div>`;
      return;
    }
    const stamp=this.attr("daily","date_releve") || this.attr("index","date_releve");
    this.latest=/^\d{4}-\d{2}-\d{2}$/.test(stamp) && Number.isFinite(Date.parse(stamp)) ? stamp : null;
    this.render();
  }
  state(key) { return this.h.states[this.ids[key]]?.state; }
  periodCurrent(key) {
    // Older releases have no period tag. Prefer the last sync over the reading date
    // because Veolia can publish its monthly total before its daily readings.
    const ref=this.attr(key,"mois_reference") || this.attr(yearKeys.has(key)?"yearly":"monthly","mois_reference");
    if (ref) return ref===this.today.slice(0,7);
    const sync=Date.parse(this.state("last_sync"));
    const updated=Date.parse(this.h.states[this.ids[key]]?.last_updated);
    const stamp=Number.isFinite(sync)?this.calendar.format(sync):
      this.latest || (Number.isFinite(updated)?this.calendar.format(updated):null);
    return !stamp || stamp.slice(0,7)===this.today.slice(0,7);
  }
  num(key) {
    const value=number(this.state(key));
    if (value==null) return null;
    if ((monthKeys.has(key) || yearKeys.has(key)) && !this.periodCurrent(key)) return null;
    if (key==="monthly_change" && this.latest && !this.latest.startsWith(this.today.slice(0,7))) return null;
    if (!waterKeys.has(key)) return value;
    const unit=this.attr(key,"unit_of_measurement");
    if (!unit) return value;
    const factor=litresPerUnit.get(unit);
    if (!factor) return null;
    const converted=value * (factor / (key==="daily"?1:1000));
    return Number.isFinite(converted)?converted:null;
  }
  attr(key,name) { return this.h.states[this.ids[key]]?.attributes?.[name]; }
  attrs(key) { return this.h.states[this.ids[key]]?.attributes || {}; }
  async loadHistory() {
    if (!this.latest) return;
    const sub=this.sub, sync=this.state("last_sync");
    const prices=this.cfg.privacy ? ["private"] :
      [this.state("water_price"),this.state("yearly_cost"),this.state("monthly_cost")];
    const source=[sub,this.latest,sync,this.zone,...prices].join("|");
    const key=source+(this.deep?"|all":"");
    if (this.request===key) return;
    this.request=key;
    this.historyError=false;
    // Going back in time only adds older days: keep the current ones on screen.
    if (this.source!==source) this.rows=null;
    this.source=source;
    const water=`veolia_compteur:eau_${sub}`,cost=`veolia_compteur:cout_${sub}`;
    const sources=this.cfg.privacy?[water]:[water,cost];
    // Include a day on either side. Group by HA's calendar, not the browser timezone.
    // The previous year feeds the comparison. Older ones are only read once the user goes back in time.
    const start=this.deep?"2000-01-01":shift(lastYear(this.latest.slice(0,4)+"-01-01"),-1);
    try {
      const data=await this.h.callWS({
        type:"recorder/statistics_during_period",statistic_ids:sources,
        period:"day",types:["state"],start_time:start+"T00:00:00Z",
        end_time:shift(this.latest,2)+"T00:00:00Z",
      });
      if (this.request!==key) return;
      const rows=new Map();
      const dateFmt=this.calendar;
      for (const id of sources) {
        for (const row of data[id] || []) {
          const d=dateFmt.format(new Date(row.start));
          if (d>this.latest) continue;
          if (!rows.has(d)) rows.set(d,{});
          rows.get(d)[id===water?"L":"€"]=number(row.state);
        }
      }
      this.rows=rows;
    } catch {
      if (this.request!==key) return;
      this.historyError=true;
    }
    if (!this.isConnected || !this.ids) return;
    if (!this.past) return this.keep(()=>this.renderChart());
    const step=this.root.querySelector(":focus")?.dataset?.step;
    this.render();
    if (step) this.focusStep(step);
  }
  // The period on screen: the latest reading or today's calendar, unless in the past.
  reference() { return this.past || (this.tab>1?this.today:this.latest); }
  firstDay() {
    let first=null;
    for (const [day,row] of this.rows || []) if (row.L!=null && (!first || day<first)) first=day;
    return first;
  }
  canGoBack() {
    if (!this.latest) return false;
    if (!this.deep || !this.rows || this.request!==this.source+"|all") return true;
    const first=this.firstDay();
    return !!first && span(this.reference(),this.tab)[0]>first;
  }
  step(direction) {
    const [start,end]=span(this.reference(),this.tab);
    const day=direction<0?shift(start,-1):shift(end,1);
    this.past=day<span(this.tab>1?this.today:this.latest,this.tab)[0]?day:null;
    if (this.past) this.deep=true;
  }
  focusStep(step) {
    const find=s=>this.root.querySelector(`[data-step="${s}"]:not(:disabled)`);
    (find(step) || find("-1") || find("1"))?.focus();
  }
  // Past periods have no sensor. Add up the daily statistics behind the chart.
  pastTotal() {
    if (!this.rows) return {volume:null,cost:null,missing:0,days:0};
    const [start,end]=span(this.past,this.tab),first=this.firstDay();
    let litres=0,cost=null,days=0,expected=0;
    for (let day=first>start?first:start;first && day<=end && day<=this.latest;day=shift(day,1)) {
      const row=this.rows.get(day);
      expected++;
      if (row?.L!=null) {litres+=row.L;days++;}
      if (row?.["€"]!=null) cost=(cost ?? 0)+row["€"];
    }
    return {volume:days?litres/1000:null,cost:days?cost:null,missing:expected-days,days};
  }
  // Daily alert threshold in the chosen unit. It follows recent usage, so it says nothing about the past.
  threshold() {
    if (this.past || this.tab===3 || this.chosen==="€" || !this.ids) return null;
    const litres=number(this.attr("high_usage","seuil_l"));
    return litres>0?litres/(this.chosen==="m³"?1000:1):null;
  }
  series() {
    const d=this.latest, lang=this.lang, u=this.chosen, ref=this.reference();
    // In the past, nothing is missing before the first day ever recorded.
    const first=this.past?this.firstDay():null;
    const gaps=this.ids?this.attr("history_gaps","dates"):null;
    const missing=new Set(Array.isArray(gaps)?gaps.filter(validDay):[]);
    const incomplete=day=>u==="€" && this.rows.get(day)?.L==null;
    const read=day=>{
      const v=this.rows.get(day)?.[u==="€"?"€":"L"];
      return v==null?null:u==="m³"?v/1000:v;
    };
    const limit=this.threshold();
    if (this.tab===3) {
      const year=ref.slice(0,4);
      return Array.from({length:12},(_,i)=>{
        const start=`${year}-${pad(i+1)}-01`;
        let total=0,days=0,expected=0,partial=false;
        for (let date=start;date<=d && date.slice(0,7)===start.slice(0,7);date=shift(date,1)) {
          if (first && date<first) continue;
          expected++;
          const v=read(date);
          if (v!=null) {total+=v;days++;partial ||= incomplete(date);}
        }
        const from=lastYear(start),to=span(from,2)[1];
        let before=0,known=0,previousPartial=false;
        for (let date=from;date<=to;date=shift(date,1)) {
          const v=read(date);
          if (v==null) {previousPartial=true;continue;}
          before+=v;known++;previousPartial ||= incomplete(date);
        }
        return {date:start,running:span(start,2)[1]>d,previous:known?before:null,previousPartial,
          value:days?total:null,partial:partial || days<expected,future:start>d || !!first && start.slice(0,7)<first.slice(0,7),
          label:when(start,lang,{month:"narrow"}),name:when(start,lang,{month:"long"})};
      });
    }
    const [from,to]=span(ref,this.tab);
    const start=this.tab===0?shift(ref,-6):from;
    const count=this.tab===2?+to.slice(-2):7;
    return Array.from({length:count},(_,i)=>{
      const date=shift(start,i);
      const label=this.tab===1?when(date,lang,{weekday:this.compact?"narrow":"short"}).replace(".",""):
        this.tab!==2 || i===0 || (i+1)%5===0 ? String(+date.slice(-2)):"";
      const value=read(date);
      const partial=value!=null && incomplete(date);
      const yearAgo=lastYear(date);
      const priorDay=this.tab===1?shift(date,-7):this.tab===2 && validDay(yearAgo)?yearAgo:null;
      const dow=new Date(date+"T12:00:00Z").getUTCDay();
      return {date,value,over:limit!=null && value!=null && value>limit,previous:priorDay?read(priorDay):null,
        previousPartial:priorDay && incomplete(priorDay),
        partial,fixedOnly:partial && missing.has(date),weekend:this.tab===2 && (dow===0 || dow===6),
        label,name:when(date,lang,{day:"numeric",month:"short"}),future:date>d || !!first && date<first};
    });
  }
  // Leave out incomplete bars: partial readings, the running month and the month
  // of the first reading would pull the average down.
  mean(data) {
    const first=this.firstDay(),year=this.reference().slice(0,4);
    const values=data.filter((p,i)=>{
      if (p.value==null || p.partial) return false;
      if (this.tab!==3) return true;
      const start=`${year}-${pad(i+1)}-01`;
      return span(start,2)[1]<=this.latest && first<=start;
    }).map(p=>p.value);
    const mean=values.reduce((sum,v)=>sum+v,0)/values.length;
    return values.length>1 && mean>0?mean:null;
  }
  renderChart() {
    const box=this.root.querySelector(".graph");
    if (!box) return;
    const t=this.t;
    const empty=(text,retry=false,wait=false)=>{
      box.innerHTML=`<div class="empty${wait?" wait":""}" role="status">${text}${retry?`<button data-action="retry">${t.retry}</button>`:""}</div>`;
    };
    if (!this.latest) return empty(t.noHistory);
    if (this.historyError) return empty(t.recorderError,true);
    if (!this.rows) return empty(t.loading,false,true);
    const data=this.series();
    if (data.every(p=>p.future)) return empty(t.waitingReading);
    if (!data.some(p=>p.value!=null)) {
      if (this.chosen==="€" && this.state("water_price")==="unknown") return empty(t.noPrice);
      return empty(t.noHistory,true);
    }
    const missing=data.filter(p=>!p.future && p.value==null).length;
    const partial=data.filter(p=>p.value!=null && p.partial).length;
    const missingLabel=this.chosen==="€"?t.missingCost:t.missing;
    const legend=[missing?`${missingLabel} · ${missing}`:"",partial?`${t.partialBars} · ${partial}`:""]
      .filter(Boolean).map(text=>`<span class="gapKey">${text}</span>`).join("");
    const peak=Math.max(0.001,...data.flatMap(p=>[p.value||0,p.previous||0]));
    const threshold=this.compact?null:this.threshold();
    // A threshold far above the bars would flatten them.
    const limit=threshold<=2*peak?threshold:null;
    const top=scaleTop(Math.max(peak,limit||0));
    const digits=v=>[0,1,2].find(n=>Math.abs(v-+v.toFixed(n))<1e-9) ?? 3;
    const unitDigits=this.chosen==="L"?0:2;
    const last=this.past && this.tab?-1:data.findLastIndex(p=>p.value!=null);
    const compare=this.tab>0 && data.some(p=>p.previous!=null);
    const previous=this.tab===1?t.previous:t.lastYear;
    const mean=this.tab===1?null:this.mean(data);
    const opens=this.tab===3?"openMonth":this.tab?"openDay":null;
    const curve=compare?data.map((p,i)=>{
      if (p.previous==null) return "";
      return `${i && data[i-1].previous!=null?"L":"M"}${(i+.5)*100/data.length} ${100-100*p.previous/top}`;
    }).join(" "):"";
    const notes=[
      compare?`<span class="trendKey"></span>${previous}`:"",
      mean!=null?`${compare?"":'<span class="meanKey"></span>'}${t.mean} ${amount(mean,this.chosen,this.lang)}`:"",
      limit!=null?`<span class="limitKey"></span>${t.limit} ${amount(limit,this.chosen,this.lang)}`:"",
    ].filter(Boolean);
    box.innerHTML=`<div class="plot ${data.length>12?"dense":""}" aria-label="${t.stats}">
      <div class="grid"></div>
      <div class="axis" aria-hidden="true">${[top,top/2,0].map(v=>`<span>${fmt(v,this.lang,digits(v))}</span>`).join("")}</div>
      ${limit==null?"":`<div class="limit" style="--ratio:${limit/top}"></div>`}${mean==null || compare?"":`<div class="mean" style="--ratio:${mean/top}"></div>`}${data.map((p,i)=>{
        const note=p.fixedOnly?t.fixedOnly:p.partial?t.partial:"";
        const value=p.future?"—":p.value==null?missingLabel:amount(p.value,this.chosen,this.lang);
        const reference=compare && !p.future && p.previous!=null
          ? `\n${previous} · ${amount(p.previous,this.chosen,this.lang)}${p.previousPartial?" · "+t.partial:p.running?" · "+t.fullMonth:""}` : "";
        const text=`${p.name} · ${value}${note && p.value!=null?" · "+note:""}${p.over?" · "+t.over:""}${reference}`;
        const kind=p.future?"future":p.value==null?"na":p.partial?"incomplete":p.value===0?"zero":"";
        return `<button class="col ${i===last?"hot":""}${p.weekend?" weekend":""}" data-point="${i}" ${opens && p.value!=null?`data-open="${p.date}"`:""} aria-label="${escape(text)}" ${p.future?"disabled":""}>
          <i class="${kind}${p.over?" over":""}" ${kind && kind!=="incomplete"?"":`style="--ratio:${Math.max(0,p.value/top)}"`}>${data.length===7 && !p.future && p.value!=null?`<em>${fmt(p.value,this.lang,unitDigits)}</em>`:""}</i><span>${p.label}</span></button>`;
      }).join("")}
      ${curve?`<svg class="trend" viewBox="0 0 100 100" preserveAspectRatio="none"><path fill="none" stroke="var(--fg)" stroke-width="1.5" stroke-dasharray="4 4" vector-effect="non-scaling-stroke" opacity=".8" d="${curve}"/></svg>`:""}
      <div class="tip" hidden></div></div>
      <div class="chartNote">${notes.length?notes.map(note=>`<span class="key">${note}</span>`).join(""):legend?"":this.tab>1?t.stats+" · Home Assistant":t.help}
        ${legend}</div>`;
    const plot=box.querySelector(".plot");
    plot.addEventListener("pointerleave",e=>{ if (e.pointerType==="mouse") this.clearTip(); });
    plot.addEventListener("focusout",()=>this.clearTip());
    // Pressing the tip must not blur the bar, which would hide the tip before the click.
    box.querySelector(".tip").addEventListener("mousedown",e=>e.preventDefault());
  }
  // Show the month or day behind a bar. Its tab leads back to where the user was.
  open(day) {
    const from=this.tab;
    this.trail={...this.trail,[from]:this.past};
    this.tab=from===3?2:0;
    this.restoreFinance=false;
    this.past=day<span(this.tab>1?this.today:this.latest,this.tab)[0]?day:null;
    if (this.past) this.deep=true;
    this.render();
  }
  clearTip() {
    this.root.querySelector(".picked")?.classList.remove("picked");
    const tip=this.root.querySelector(".tip");
    if (tip) tip.hidden=true;
  }
  pick(col) {
    if (col.disabled || col.classList.contains("picked")) return;
    this.clearTip();
    const tip=this.root.querySelector(".tip");
    if (!tip) return;
    col.classList.add("picked");
    tip.textContent=col.getAttribute("aria-label");
    const {open}=col.dataset;
    if (open) tip.dataset.hint=this.t[this.tab===3?"openMonth":"openDay"];
    else delete tip.dataset.hint;
    tip.hidden=false;
    const half=tip.offsetWidth/2;
    tip.style.left=`${Math.max(half,Math.min(col.offsetLeft+col.offsetWidth/2,col.parentElement.clientWidth-half))}px`;
  }
  action(event) {
    const button=event.target.closest("button");
    if (!button) {
      const details=event.target.closest("summary")?.parentElement;
      if (details) {
        // Fold here rather than after the click, while the height is kept.
        event.preventDefault();
        details.open=!details.open;
        if (details.dataset.fold) {
          this.prefs.open[details.dataset.fold]=details.open;
          this.savePrefs();
        }
      }
    }
    if (!button && event.target.closest(".tip")) {
      const day=this.root.querySelector(".picked")?.dataset.open;
      if (day) return this.open(day);
    }
    if (!button || button.disabled) { this.clearTip(); return; }
    const {action,point,more,period,unit,due,step}=button.dataset;
    if (due!=null) {
      const current=this.root.querySelector(".steps [aria-pressed=true]");
      current?.setAttribute("aria-pressed","false");
      const output=this.root.querySelector(".plan output");
      output.hidden=current===button;
      output.textContent=output.hidden?"":button.getAttribute("aria-label");
      button.setAttribute("aria-pressed",String(!output.hidden));
      return;
    }
    if (point!=null) {
      if (!button.dataset.open || event.detail!==0 && !this.armed) return this.pick(button);
      this.open(button.dataset.open);
      if (event.detail===0) this.root.querySelector(`[data-period="${this.tab}"]`)?.focus();
      return;
    }
    if (more && this.ids[more]) {
      this.dispatchEvent(new CustomEvent("hass-more-info",{detail:{entityId:this.ids[more]},bubbles:true,composed:true}));
      return;
    }
    if (action==="refresh") return this.refresh();
    if (action==="layout") {
      this.prefs.compact=!this.compact;
      this.savePrefs();
      this.snapshot=null;
      return this.update();
    }
    if (action==="retry") this.request=this.source=null;
    else if (step!=null) this.step(+step);
    else if (action==="now") this.past=null;
    else if (period!=null) {
      this.tab=+period;
      this.restoreFinance=false;
      this.past=this.trail?.[period] ?? null;
      this.trail=null;
    }
    else if (unit!=null) this.unit=units[+unit];
    else return;
    this.render();
    if (step!=null || action==="now") {
      if (event.detail===0) this.focusStep(step ?? "-1");
      return;
    }
    if (event.detail===0) this.root.querySelector(period!=null?`[data-period="${period}"]`:`[data-unit="${unit}"]`)?.focus();
  }
  syncTime(value,exact=false) {
    const time=Date.parse(value);
    if (!Number.isFinite(time)) return null;
    return new Date(time).toLocaleString(this.lang,{timeZone:this.zone,month:"short",day:"numeric",
      hour:"2-digit",minute:"2-digit",second:exact?"2-digit":undefined});
  }
  retryNotice() {
    const after=this.attr("last_sync","manual_available_at");
    return Date.parse(after)>Date.now()?`${this.t.retryAt} · ${this.syncTime(after,true)}`:"";
  }
  syncProblem() {
    const status=this.attr("last_sync","sync_status");
    if (status==="reauth") return this.t.reauth;
    if (status==="failed") return [this.t.failed,this.retryNotice()].filter(Boolean).join(" ");
    return "";
  }
  refreshError(error) {
    const t=this.t;
    if (error?.code==="unauthorized") return t.denied;
    if (error?.translation_domain==="veolia_compteur") {
      switch (error.translation_key) {
        case "refresh_reauth": return t.reauth;
        case "refresh_busy": return t.busy;
        case "refresh_wait": {
          const seconds=Number(error.translation_placeholders?.seconds);
          if (Number.isSafeInteger(seconds) && seconds>0) return t.wait(seconds);
        }
      }
    }
    return this.syncProblem() || t.failed;
  }
  async refresh() {
    if (this.busy || !this.ids?.refresh) return;
    const id=this.ids.refresh;
    const token=this.refreshToken={};
    clearTimeout(this.timer);
    this.message=this.attr("last_sync","sync_status")==="reauth"
      ?this.t.reauth:this.retryNotice();
    this.messageKind="warn";
    if (!this.message) {
      const before=this.state("last_sync");
      this.busy=true;
      this.render();
      try {
        await this.h.callService("button","press",{entity_id:id});
        if (this.refreshToken!==token) return;
        const success=Date.parse(this.state("last_sync"))>Date.parse(before);
        this.message=success?this.t.synced:this.t.sent;
        this.messageKind="good";
      } catch (error) {
        if (this.refreshToken!==token) return;
        this.message=this.refreshError(error);
      }
      this.busy=false;
    }
    this.render();
    this.timer=setTimeout(()=>{
      if (this.refreshToken!==token) return;
      this.message="";
      if (this.isConnected) this.render();
    },this.messageKind==="good"?3500:8000);
  }
  status(key,title) {
    const value=this.state(key);
    if (!value) return "";
    const active=value==="on",known=value==="off" || active;
    const kind=known?(active?"bad":"good"):"unknown";
    const state=known?(active?this.t.alert:this.t.normal):"—";
    const caption=value==="off"?(key==="high_usage"?this.t.noHigh:this.t.noLeak):title;
    return `<button class="chip ${kind}" data-more="${key}" aria-label="${title} : ${state}">
      ${icon(!known?"help-circle-outline":active?"alert-circle-outline":"check-circle-outline")}${caption}${known?"":" · —"}</button>`;
  }
  gapDates() {
    const dates=this.attr("history_gaps","dates");
    return Array.isArray(dates)?dates.slice(-5).filter(validDay)
      .map(day=>when(day,this.lang,{day:"numeric",month:"short"})).join(" · "):"";
  }
  issue(diff,key) {
    const t=this.t;
    let label,detail="";
    if (diff) {
      label=key==="year_delta"?t.yearGap:t.monthGap;
      detail=(diff>0?"+":"")+amount(diff,"L",this.lang);
    } else {
      const count=this.num("history_gaps");
      if (count>0) {
        key="history_gaps";
        label=t.gapLabel(count);
        if (count===1) detail=this.gapDates();
      } else {
        if (this.state("consistency_problem")!=="on") return "";
        key="consistency_problem";
        label=t.mismatch;
      }
    }
    return `<button class="issue warn" data-more="${key}">${icon("information-outline")}${label}
      ${detail?`<b>${detail}</b>`:""}</button>`;
  }
  details() {
    const t=this.t;
    const lines=metrics.map((key,i)=>{
      const day=this.attr(key,"date_releve") || (this.attr(key,"mois")?this.attr(key,"mois")+"-01":null);
      const date=day && Number.isFinite(Date.parse(day))?when(day,this.lang,{day:i<7?"numeric":undefined,month:"long"}):"";
      const value=this.num(key);
      const str=i<5?(value==null?"—":`${fmt(value,this.lang,2)} L/${this.lang==="fr"?"j":"d"}`):amount(value,i<7?"L":"m³",this.lang);
      return `<button class="metric row" data-more="${key}"><span>${t.metrics[i]}${date?`<small>${date}</small>`:""}</span><b>${str}</b></button>`;
    }).join("");
    const times=[["last_sync",t.lastSync],["next_sync",t.nextSync]].map(([key,label])=>{
      const time=this.syncTime(this.state(key));
      return time?`<button data-more="${key}"><span>${label}</span><b>${time}</b></button>`:"";
    }).join("");
    const gaps=this.num("history_gaps");
    const preview=this.gapDates();
    const history=gaps==null?"":`<button data-more="history_gaps"><span>${t.gaps}</span><b>${fmt(gaps,this.lang)}</b></button>
      ${gaps>0 && preview?`<small>${gaps>5?"… · ":""}${preview}</small>`:""}`;
    return `<div class="syncInfo">${times}${history}</div>${lines}`;
  }
  financeLine(key,label,value,note="") {
    const tag=this.ids[key]?"button":"div";
    return `<${tag} class="metric row" data-more="${key}">
      <span>${label}${note?`<small>${note}</small>`:""}</span><b>${value}</b></${tag}>`;
  }
  disclosure(key,label,content,open=false) {
    const shown=this.prefs?.open[key] ?? open;
    return `<details class="${key}" data-fold="${key}" ${shown?"open":""}><summary>${label}${icon("chevron-down")}</summary>${content}</details>`;
  }
  // Every section folds behind its title and key figure.
  panel(key,label,value,content,{open=true,note="",closedValue=false}={}) {
    if (!content) return "";
    const figure=value?`<b ${closedValue?'class="closed"':""}>${value}</b>`:"";
    return `<div class="panel ${key}">${note}${this.disclosure("fold-"+key,`<span>${label}</span>${figure}`,`<div class="body">${content}</div>`,open)}</div>`;
  }
  nextDebit(plan) {
    const {lang,t,today}=this;
    const day=plan?plan.next?.date:this.state("next_payment_date");
    const value=plan?plan.next?.amount:this.num("next_payment");
    if (!validDay(day) || day<today) {
      const empty=plan?!plan.items.length:this.num("plan_count")===0;
      const none=plan || this.state("plan_active")==="off" || this.num("future_count")===0;
      return `<div class="notice">${empty?t.noPlan:none?t.noNext:t.noData}</div>`;
    }
    // Both dates are calendar days in HA, so DST cannot change the countdown.
    const days=(Date.parse(day)-Date.parse(today))/86400000;
    const until=days===0?t.today:days===1?t.tomorrow:t.remaining(days);
    const date=when(day,lang,{weekday:"long",day:"numeric",month:"long",year:"numeric"});
    return `<button class="debit" data-more="next_payment">
      <svg class="stream" viewBox="0 0 360 110" preserveAspectRatio="none" aria-hidden="true">
        ${Array.from({length:9},(_,i)=>`<path d="M0 ${76+i*4} Q88 ${15+i*8} 184 78 T365 ${41+i*6}" stroke="currentColor" fill="none" stroke-width=".8"/>`).join("")}
      </svg>
      <span class="cap">${t.next}</span>
      <span class="row"><strong>${value==null?"—":`${fmt(value,lang,2)} <em>€</em>`}</strong>
        <span class="until">${icon("calendar")}${until}</span></span>
      <time datetime="${day}">${date}</time></button>`;
  }
  timeline(plan,extra="") {
    if (!plan?.items.length) return "";
    const {lang,t}=this;
    const dots=[],rows=[];
    for (const item of plan.items) {
      const {date,amount:value,status}=item;
      const kind=item===plan.next?"next":status;
      const label=item===plan.next?t.nextMark:t[status];
      const style=status==="paid"?"good":status==="unconfirmed"?"warn":"unknown";
      const text=shortDate(date,lang),money=amount(value,"€",lang);
      const mark={paid:"✓",unconfirmed:"!",excluded:"×",next:"●",upcoming:""}[kind];
      dots.push(`<button class="${kind}" data-due="${date}" aria-pressed="false"
        aria-label="${text} · ${money} · ${label}"><i aria-hidden="true">${mark}</i></button>`);
      rows.push(`<div class="due"><time>${text}</time><span class="badge ${style}">${label}</span><b>${money}</b></div>`);
    }
    const usual=this.num("usual_payment");
    const detail=usual==null?"":this.financeLine("usual_payment",t.usual,amount(usual,"€",lang));
    return `<div class="steps" role="group" aria-label="${t.plan}">${dots.join("")}</div><output hidden></output>
      ${this.disclosure("schedule",t.plan,extra+detail+rows.join(""))}`;
  }
  paymentSummary(plan,compact) {
    const {lang,t}=this;
    const count=plan?.count ?? this.num("plan_count");
    if (!count) return "";
    const paid=this.num("plan_paid"),total=this.num("plan_total");
    const percent=this.num("plan_progress");
    const future=plan?.future ?? this.num("future_count");
    const upcoming=plan?.futureAmount ?? this.num("plan_future");
    const money=n=>amount(n,"€",lang);
    const confirmed=plan?`${t.confirmed} · ${plan.paid}/${count}`:t.confirmed;
    const progress=compact || paid==null || total==null?confirmed:t.paidOf(money(paid),money(total));
    const pending=plan?.pending?`<div class="row pending"><span>${t.pending} · ${plan.pending}</span><b>${money(plan.pendingAmount)}</b></div>`:"";
    return `<button class="row progress" data-more="plan_paid"><span>${progress}</span>
        ${percent==null?"":`<b class="percent">${fmt(percent,lang,Number.isInteger(percent)?0:2)} %</b>`}</button>
      ${percent==null?"":`<div class="track"><i style="width:${Math.max(0,Math.min(100,percent))}%"></i></div>`}
      ${compact || progress===confirmed?"":`<div class="counts">${confirmed}</div>`}
      ${pending}${this.financeLine("plan_future",future==null?t.future:`${t.future} · ${future}`,money(upcoming))}`;
  }
  annualComparison(key,label) {
    const {t,lang}=this,year=+this.today.slice(0,4);
    const names=[key+"_year",key+"_previous_year"];
    const values=names.map(k=>this.num(k));
    const [current,previous]=values;
    // Negative invoice totals are credits. Do not draw them as spending.
    const max=Math.max(0,...values);
    const meta=this.attrs(names[0]);
    const reference=meta.reference_total;
    const valid=meta.reference_year===year-1 && Number.isInteger(meta.periods) && meta.periods>0 &&
      (meta.reliability==="confirmed" || meta.reliability==="estimated") &&
      Number.isFinite(reference) && reference>0 && previous>=reference && current!=null && current>=0;
    const delta=valid?(current/reference-1)*100:null;
    const format=v=>key==="billed"?billedVolume(v,lang):amount(v,"€",lang);
    let comparison=current!=null && previous!=null?`<small class="row basis">${t.noComparison}</small>`:"";
    if (Number.isFinite(delta)) {
      const rounded=Math.round(delta*10)/10 || 0;
      const change=`${rounded>0?"↗ +":rounded<0?"↘ ":""}${fmt(rounded,lang,1)} %`;
      const quality=meta.reliability==="estimated"?" · "+t.reliability.estimated:"";
      comparison=`<div class="row basis"><span>${t.sameCycles}${quality}<br>${year-1} · ${format(reference)}</span>
        <span class="change">${change}</span></div>`;
    }
    const bars=values.map((v,i)=>{
      const value=format(v);
      const fill=v>0?`<i style="width:${100*v/max}%"></i>`:"";
      return `<button class="bar" data-more="${names[i]}" aria-label="${label} · ${year-i} : ${value}">
        <span>${year-i}</span><span class="track">${fill}</span><b>${value}</b></button>`;
    }).join("");
    return `<div class="comparison"><div class="row"><b>${label}</b></div>${bars}${comparison}</div>`;
  }
  priceStatus(key,label) {
    const {t}=this, state=this.state(key);
    const map=key==="price_match"?t.priceMatch:t.forecastSource;
    const known=state && Object.hasOwn(map,state);
    const kind=known?(state==="confirmed" || state==="confirmed_bill"?"good":state==="estimated" || state==="estimated_bill"?"warn":"unknown"):"unknown";
    const text=known?map[state]:state==="unavailable" || state==="unknown"?t.reliability.unavailable:"—";
    return `<button class="metric row price-status" data-more="${key}">
      <span>${label}</span><b class="badge ${kind}">${escape(text)}</b></button>`;
  }
  reliabilityClass(value) { return value==="confirmed"?"good":value==="estimated" || value==="global_estimate"?"warn":"unknown"; }
  priceMetric(key,label,value) {
    const {t}=this, attrs=this.attrs(key), rel=attrs.reliability;
    const badge=rel && Object.hasOwn(t.reliability,rel)?`<span class="badge ${this.reliabilityClass(rel)}">${t.reliability[rel]}</span>`:"";
    const reason=attrs.reason && Object.hasOwn(t.annualReason,attrs.reason)?t.annualReason[attrs.reason]:"";
    const meta=badge || reason?`<span class="priceMeta">${badge}${reason?`<span class="priceReason">${reason}</span>`:""}</span>`:"";
    return `<button class="metric row price-metric" data-more="${key}">
      <span class="priceLabel">${label}${meta}</span><b>${value}</b></button>`;
  }
  pricing() {
    if (!priceKeys.some(key=>this.ids[key])) return "";
    const {t,lang}=this, rows=[];
    if (this.ids.price_match) rows.push(this.priceStatus("price_match",t.priceReliability));
    if (this.ids.estimated_invoice_price && (this.state("price_match")!=="confirmed" || this.num("estimated_invoice_price")!=null)) {
      rows.push(this.financeLine("estimated_invoice_price",t.priceEstimate,unitPrice(this.num("estimated_invoice_price"),lang)));
    }
    if (this.ids.estimated_variable_price) rows.push(this.financeLine("estimated_variable_price",t.priceExcludingFee,unitPrice(this.num("estimated_variable_price"),lang)));
    if (this.ids.forecast_price_source) rows.push(this.priceStatus("forecast_price_source",t.priceForecast));
    return `${rows.join("")}<small class="note">${t.priceFootnote}</small>`;
  }
  annualPrices() {
    if (!annualPriceKeys.some(key=>this.ids[key])) return "";
    const {t,lang}=this, year=+this.today.slice(0,4), rows=[];
    for (const [key,y] of [["billed_price_year",year],["billed_price_previous_year",year-1]]) {
      if (this.ids[key]) rows.push(this.priceMetric(key,`${y}`,unitPrice(this.num(key),lang)));
    }
    if (this.ids.billed_price_change) {
      // Older versions could calculate a price change from unmatched calendar totals.
      const raw=this.attr("billed_price_change","reliability")==="global_estimate"?null:this.num("billed_price_change");
      const change=raw==null?null:(Math.round(raw*100)/100 || 0);
      const text=change==null?"—":change===0?`${fmt(0,lang,2)} %`:`${change>0?"↗ +":"↘ "}${fmt(change,lang,2)} %`;
      rows.push(this.priceMetric("billed_price_change",t.priceEvolution,text));
    }
    return `<div class="annual-prices"><b>${t.priceAnnualTitle}</b>${rows.join("")}</div>`;
  }
  billing() {
    const {t,lang}=this;
    const start=this.state("billed_start"),end=this.state("billed_end");
    const range=validDay(start) && validDay(end)?`${shortDate(start,lang)} – ${shortDate(end,lang)}`:"";
    const price=this.num("invoice_price"),delta=this.num("invoice_delta"),volume=this.num("billed_volume_delta");
    // Absent when every invoice is usable, and with older integrations.
    const ignored=this.attr("invoiced_year","ignored_invoices");
    const help=[volume==null?t.volumeHelp:"",price==null?t.billHelp:"",delta==null?t.costHelp:""].filter(Boolean);
    const ignoredNote=Number.isInteger(ignored) && ignored>0?`<small class="note ignored">${t.ignored(ignored)}</small>`:"";
    const total=amount(this.num("invoice_amount"),"€",lang),issued=shortDate(this.state("invoice_date"),lang);
    const details=`${this.financeLine("invoice_amount",t.invoiceDate,issued)}
        ${this.financeLine("billed_volume",t.billed,billedVolume(this.num("billed_volume"),lang),range)}
        ${this.financeLine("billed_index",t.billedIndex,billedVolume(this.num("billed_index"),lang))}
        ${this.financeLine("billed_volume_delta",t.comparison,billedVolume(volume,lang))}
        ${this.financeLine("invoice_price",t.averagePrice,unitPrice(price,lang))}
        ${this.financeLine("invoice_delta",t.difference,amount(delta,"€",lang))}
        ${price==null?"":`<small class="note">${t.priceHelp}</small>`}
        ${help.length?this.disclosure("help",t.compareHelp,help.map(note=>`<small>${note}</small>`).join("")):""}`;
    const annual=`${this.annualComparison("invoiced",t.invoiced)}${this.annualComparison("billed",t.billedYear)}
        ${this.annualPrices()}
        <small class="note">${t.records}</small>`;
    const open=this.wide;
    return `<section>
      ${this.panel("billing",t.invoice,total,details,{open,note:ignoredNote})}
      ${this.panel("price",t.priceTitle,unitPrice(price ?? this.num("estimated_invoice_price"),lang),this.pricing(),{open,closedValue:true})}</section>
      ${this.panel("annual",t.annualBills,amount(this.num("invoiced_year"),"€",lang),annual,{open,closedValue:true})}`;
  }
  finances() {
    const {lang,t}=this;
    const schedule=this.state("plan_total")==="unavailable"?null:this.attr("plan_total","schedule");
    const plan=paymentPlan(schedule,this.today);
    const next=this.nextDebit(plan);
    const summary=this.paymentSummary(plan,false);
    const last=this.num("last_payment");
    const more=(summary?this.financeLine("plan_end",t.end,shortDate(this.state("plan_end"),lang)):"")+
      (last==null?"":this.financeLine("last_payment",t.lastPaid,amount(last,"€",lang),shortDate(this.state("last_payment_date"),lang)));
    const items=plan?.items.length;
    if (this.compact) return `<section class="finance">${next}<div class="mini">${this.paymentSummary(plan,true)}
      ${this.financeLine("invoice_amount",t.invoice,amount(this.num("invoice_amount"),"€",lang))}</div></section>`;
    const future=plan?.future ?? this.num("future_count");
    const active=future==null?this.state("plan_active")==="on":future>0;
    const percent=this.num("plan_progress");
    const full=summary || items?this.panel("plan",t.debit+(active?` <span class="badge good">${t.active}</span>`:""),
      percent==null?"":`${fmt(percent,lang)} %`,`${summary}${items?this.timeline(plan,more):more}`,{closedValue:true}):"";
    return `<section class="finance"><section>${next}${full}</section>${this.billing()}</section>`;
  }
  render() { this.keep(()=>this.draw()); }
  draw() {
    if (!this.ids) return;
    this.wide=this.isWide();
    const discreet=!!this.cfg.privacy;
    const states=discreet?[]:Object.keys(financial).map(key=>this.state(key)).filter(Boolean);
    const enabled=states.length>0;
    if (!enabled && this.tab===periods.length) {
      this.restoreFinance=true;
      this.tab=0;
    } else if (enabled && this.restoreFinance) {
      this.tab=periods.length;
      this.restoreFinance=false;
    }
    const {t,lang,tab,latest,compact}=this;
    const inFinance=tab===periods.length;
    const choices=discreet?units.slice(0,2):units;
    const unit=this.chosen=choices.includes(this.unit)?this.unit:(tab?"m³":"L");
    const whenRead=when(latest,lang,{day:"numeric",month:"short"});
    const unitBar=`<div class="switch">${choices.map((u,i)=>`<button data-unit="${i}" aria-pressed="${unit===u}">${u}</button>`).join("")}</div>`;
    const title=this.cfg.title || t.water;
    const subtitle=this.busy?t.waiting:`${t.read} · ${whenRead}`;
    const problem=this.syncProblem();
    const feedback=this.busy?"":(this.messageKind==="warn" && this.message) || problem || this.message;
    const leaking=this.state("suspected_leak")==="on";
    const tone=problem?"warn":this.messageKind;
    const header=`
      <header><div class="brand">${logo}</div>
        <div class="name"><b>${escape(title)}</b><div class="small" role="status">${escape(subtitle)}</div></div>
        <button class="round" data-action="layout" title="${compact?t.expand:t.shrink}" aria-label="${compact?t.expand:t.shrink}">${icon(compact?"expand":"shrink")}</button>
        <button class="round refresh${this.busy?" busy":""}" data-action="refresh" title="${t.refresh}" aria-label="${t.refresh}" ${this.busy || !this.ids.refresh || !this.state("refresh") || this.state("refresh")==="unavailable"?"disabled":""}>${icon("refresh")}</button>
      </header>
      ${feedback?`<div class="syncNotice ${tone}" role="status">${escape(feedback)}</div>`:""}
      <nav class="tabs ${enabled?"finance-tabs":""}">${(enabled?tabs:periods).map((p,i)=>`<button data-period="${i}" aria-pressed="${i===tab}">${t[p]}</button>`).join("")}</nav>
      ${leaking?`<button class="alarm" data-more="suspected_leak">${icon("alert-circle-outline")}<span><b>${t.leak}</b><small>${t.leakHelp}</small></span>${icon("chevron-right")}</button>`:""}`;
    if (inFinance) {
      this.root.innerHTML=header+(states.every(v=>v==="unavailable")?`<div class="empty">${t.offline}</div>`:this.finances());
      return;
    }
    const past=this.past, total=past?this.pastTotal():null;
    const pastAvg=past && tab>0 && total.days>1 && total.volume!=null?total.volume*1000/total.days:null;
    const key=keys[tab];
    const isYear=tab===3, money=unit==="€";
    const volume=past?asVolume(total.volume,tab?"m³":"L"):this.num(key);
    const cost=discreet?null:past?total.cost:this.num(key+"_cost");
    const m3=volume==null?null:tab?volume:volume/1000;
    const main=money?cost:asVolume(m3,unit);
    const mainText=main==null?"—":fmt(main,lang,money?2:unit==="L"?0:3);
    const other=money?amount(volume,tab?"m³":"L",lang):amount(cost,"€",lang);
    const changeKey=["day_change","weekly_change","monthly_change","year_change"][tab];
    const delta=past?null:this.num(changeKey);
    const base=isYear?"yearly":"monthly", prediction=isYear?"forecast_year":"forecast_month";
    const ratio=ratioOf(this.num(base),this.num(prediction));
    const level=past?null:tab===0?ratioOf(volume,number(this.attr("high_usage","seuil_l"))):
      tab===1?ratioOf(volume,this.num("previous_week")):ratio;
    const missing=this.attr("yearly","mois_manquants") ?? this.attr("yearly_cost","mois_manquants");
    const gaps=isYear && this.periodCurrent("yearly") && Array.isArray(missing)
      ? missing.filter(m=>Number.isInteger(m) && m>=1 && m<=+this.today.slice(5,7)):[];
    const pending=tab>=2 && volume==null && (!this.periodCurrent(key) ||
      (isYear?gaps.length===1 && gaps[0]===+this.today.slice(5,7) && !latest?.startsWith(this.today.slice(0,7)):
        this.state(key)==="unknown"));
    const notice=past?(total.missing?t.gapLabel(total.missing):""):pending?t.pendingTotal:gaps.length?
      t.missingTotals+" · "+gaps.map(m=>when(this.today.slice(0,4)+"-"+pad(m)+"-01",lang,{month:"short"})).join(", "):"";
    const diffKey=isYear?"year_delta":"month_delta", diff=this.num(diffKey);
    const [from,to]=past?span(past,tab):[];
    const year=past && past.slice(0,4)!==this.today.slice(0,4)?"numeric":undefined;
    const periodText=past?[
      when(past,lang,{day:"numeric",month:"long",year}),
      `${when(from,lang,{day:"numeric",month:"short"})} – ${when(to,lang,{day:"numeric",month:"short",year})}`,
      when(past,lang,{month:"long",year:"numeric"}),past.slice(0,4),
    ][tab]:[
      when(latest,lang,{day:"numeric",month:"long"}),
      latest?`${when(shift(latest,-((new Date(latest+"T12:00:00Z").getUTCDay()+6)%7)),lang,{day:"numeric",month:"short"})} – ${whenRead}`:"—",
      when(this.today,lang,{month:"long",year:"numeric"}),this.today.slice(0,4),
    ][tab];
    const price=discreet?null:this.num("water_price");
    const summary=(k,text,style)=>`<button class="${style}" data-more="${k}${money?"_cost":""}">
      <span class="small">${text}</span><strong>${amount(this.num(money?k+"_cost":k),money?"€":"m³",lang)}</strong>
      ${discreet?"":`<small>${amount(this.num(money?k:k+"_cost"),money?"m³":"€",lang)}</small>`}</button>`;
    // The banner already covers a leak. The compact layout only shows active alerts.
    const chips=[["suspected_leak",t.leak],["high_usage",t.high],["away_usage",t.away],["reading_overdue",t.overdue]]
      .filter(([k])=>{
        const on=this.state(k)==="on";
        if (k==="suspected_leak") return !on && !compact;
        if (k==="away_usage") return on && !discreet;
        return on || k==="high_usage" && !compact;
      }).map(([k,label])=>this.status(k,label)).join("");
    const arrow=(step,label,name,enabled)=>`<button data-step="${step}" title="${label}" aria-label="${label}" ${enabled?"":"disabled"}>${icon(name)}</button>`;
    const steppers=!latest?"":`<span class="steppers">${arrow(-1,t.before,"chevron-left",this.canGoBack())}${arrow(1,t.after,"chevron-right",!!past)}</span>`;
    // A sensor only knows the current period, so past values do not open one.
    const link=(entity,attrs,content)=>past?`<div ${attrs}>${content}</div>`:`<button data-more="${entity}" ${attrs}>${content}</button>`;
    this.root.innerHTML=header+`
      <div class="period">${steppers}<span class="when">${periodText}</span>${unitBar}</div>
      <div class="overview">
      <section class="hero row">
        <svg class="stream" viewBox="0 0 400 170" preserveAspectRatio="none" aria-hidden="true">
          ${Array.from({length:12},(_,i)=>`<path d="M0 ${152+i*2} C190 ${178-i*5},245 ${36+i*11},400 ${94-i*6}" stroke="currentColor" fill="none" stroke-width=".6"/>`).join("")}
        </svg>
        <div class="reading">
          ${notice?`<div class="small" role="status">${notice}</div>`:""}
          ${link(key+(money?"_cost":""),`class="value ${mainText.length>8?"wide":mainText.length>5?"long":""}"`,`${mainText} <span>${unit}</span>`)}
          ${discreet?"":`<div class="secondary">${link(key+(money?"":"_cost"),`title="${money?t.actual:t.cost}"`,other)}</div>`}
          ${!compact && pastAvg!=null?`<div class="small">${t.mean} · ${fmt(pastAvg,lang,0)}\u00a0L/${lang==="fr"?"j":"d"}</div>`:""}
          ${past?`<button class="delta now" data-action="now" title="${t.back}">${compact?t.nowShort:t.now}${icon("chevron-right")}</button>`:delta==null?"":`<button class="delta" data-more="${changeKey}" title="${t.volume} ${t.compare[tab]}"><span class="badge ${delta>0?"warn":"good"}">${delta>0?"↗ +":delta<0?"↘ ":""}${fmt(delta,lang,2)} %</span>${compact?"":(money?t.volume+" · ":"")+t.compare[tab]}</button>`}
        </div>
        ${compact || past?"":`<div class="gauge">${droplet(level)}${level==null?"":`<div><b>${fmt(level*100,lang)} %</b><small>${tab===0?t.threshold:tab===1?t.prior:t.projected}</small></div>`}</div>`}
      </section>
      ${compact?`<div class="chart"><div class="graph"></div></div>`:
        this.panel("chart",(past && t.pastCharts[tab]) || t.charts[tab],"",`<div class="graph"></div>`)}
      </div>
      ${compact || past?"":this.panel("forecast",t.forecast,amount(this.num(money?prediction+"_cost":prediction),money?"€":"m³",lang),`<div class="${tab>1?"alone":"pair"}">
        ${tab>1?"":summary(base,t.current,"actual")}
        ${summary(prediction,t.forecastEnd[isYear?1:0],"estimate")}</div>
        ${ratio==null?"":`<div class="track" title="${fmt(ratio*100,lang)} % ${t.projected}"><i style="width:${Math.min(100,ratio*100)}%"></i></div>`}`,{closedValue:true})}
      ${chips?`<div class="status">${chips}</div>`:""}
      ${this.issue(diff,diffKey)}
      ${compact?"":this.panel("meter",t.more,this.ids.index?`<small>${t.index}</small> ${amount(this.num("index"),"m³",lang)}`:"",`
        <button class="metric row" data-more="index"><span>${t.index}</span><b>${amount(this.num("index"),"m³",lang)}</b></button>
        ${discreet?"":`<button class="metric row" data-more="water_price"><span>${t.rate}</span><b>${unitPrice(price,lang)}</b></button>`}
        ${this.details()}`,{open:false,closedValue:true})}`;
    this.loadHistory();
    this.renderChart();
  }
}

class VeoliaEditor extends HTMLElement {
  setConfig(config) {this.config=config; this.draw();}
  set hass(h) {this.h=h; this.draw();}
  draw() {
    if (!this.h || !this.config) return;
    const lang=language(this.h),t=labels[lang];
    if (!this.form) {
      this.form=document.createElement("ha-form");
      this.form.addEventListener("value-changed",e=>{
        e.stopPropagation();
        const config={...this.config,...e.detail.value};
        for (const k of ["unit","meter"]) if (config[k]==="auto") delete config[k];
        this.dispatchEvent(new CustomEvent("config-changed",{detail:{config},bubbles:true,composed:true}));
      });
      this.append(this.form);
    }
    this.form.hass=this.h;
    const groups=meters(this.h,this.meterCache ||= {});
    if (this.lang!==lang || this.groups!==groups || this.devices!==this.h.devices) {
      this.lang=lang;
      this.groups=groups;
      this.devices=this.h.devices;
      const select=(name,values)=>({name,selector:{select:{mode:"dropdown",options:values.map(value=>({value,label:t[value==="home-assistant"?"homeAssistant":value]||value}))}}});
      const meterOptions=[{value:"auto",label:t.auto},...[...groups].map(([sub,ids])=>{
        const devId=this.h.entities?.[ids.daily || ids.index]?.device_id;
        const dev=devId && this.h.devices?.[devId];
        const devName=dev?.name_by_user || dev?.name;
        const label=devName && devName!==sub?(devName.includes(sub)?devName:`${devName} (${sub})`):sub;
        return {value:sub,label};
      })];
      this.form.computeLabel=field=>field.name==="unit"?t.variant:t[field.name];
      this.form.schema=[
        {name:"title",selector:{text:{}}},
        {name:"meter",selector:{select:{mode:"dropdown",options:meterOptions}}},
        select("period",tabs),select("unit",["auto",...units]),
        select("theme",["auto","light","dark","home-assistant"]),{name:"compact",selector:{boolean:{}}},
        {name:"privacy",selector:{boolean:{}}},
      ];
    }
    if (this.last!==this.config) {
      this.last=this.config;
      this.form.data={title:t.water,period:"day",meter:"auto",unit:"auto",theme:"auto",compact:false,privacy:false,...this.config};
    }
  }
}
if (!customElements.get(TAG)) {
  customElements.define(TAG+"-editor",VeoliaEditor);
  customElements.define(TAG,VeoliaCard);
  window.customCards=window.customCards || [];
  window.customCards.push({type:TAG,name:"Veolia Compteur",preview:true,description:`Eau · Water · ${VERSION}`});
}
