// Run with node --test. Load the shipped module with just the Lovelace host stubs.
const test = require("node:test");
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const {runInNewContext} = require("node:vm");

const elements = new Map();
const clock = class extends Date {
  static now() { return Date.parse(clock.instant); }
};
clock.instant = "2026-06-15T12:00:00Z";
const context={
  HTMLElement: class {}, window:{}, Date:clock, setTimeout:()=>1, clearTimeout:()=>{},
  customElements:{get:name=>elements.get(name), define:(name,cls)=>elements.set(name,cls)},
  document:{createElement:()=>({addEventListener(){}})},
};
runInNewContext(readFileSync(join(__dirname,"../custom_components/veolia_compteur/www/ha-veolia-compteur-card.js"),"utf8"),context);
const Card = elements.get("veolia-compteur-card");
const Editor = elements.get("veolia-compteur-card-editor");

function card(h,meter) {
  const c = Object.create(Card.prototype);
  c.root = {querySelector:()=>null};
  c.isConnected = true;
  c.setConfig({theme:"light",meter,period:"finances"});
  c.hass = h;
  return c;
}

function home() {
  return {config:{time_zone:"Europe/Paris"},entities:{},states:{}};
}

function addMeter(h,area,sub,invoice,dailySub=sub) {
  const ids = {};
  for (const [key,suffix,state] of [
    ["daily","derniere_consommation_journaliere_publiee","120"],
    ["index","index_du_compteur","10"],
    ["invoice_amount","derniere_facture_ttc",invoice],
  ]) {
    const id = `sensor.${area}_veolia_compteur_${key==="daily"?dailySub:sub}_${suffix}`;
    ids[key] = id;
    h.entities[id] = {device_id:area,translation_key:key};
    h.states[id] = {state,attributes:{}};
  }
  return ids;
}

test("a renamed daily sensor cannot move another device's invoices to the selected meter",()=>{
  const h = home();
  const a = addMeter(h,"a","100","12");
  const b = addMeter(h,"b","200","34","100");
  for (const states of [h.states,Object.fromEntries(Object.entries(h.states).reverse())]) {
    for (const [sub,expected] of [["100",a],["200",b]]) {
      const c = card({...h,states},sub);
      assert.equal(c.ids?.daily,expected.daily);
      assert.equal(c.ids?.index,expected.index);
      assert.equal(c.ids?.invoice_amount,expected.invoice_amount);
    }
  }
});

test("indistinguishable meter names fail closed",()=>{
  const h = home();
  addMeter(h,"a","100","12");
  addMeter(h,"b","100","34");
  assert.equal(card(h,"100").ids,undefined);
});

test("a partially loaded device cannot claim another registered meter",()=>{
  const h = home();
  addMeter(h,"a","100","12");
  const b = addMeter(h,"b","200","34","100");
  h.states = {[b.daily]:h.states[b.daily],[b.invoice_amount]:h.states[b.invoice_amount]};
  assert.equal(card(h,"100").ids,undefined);
  for (const entity of Object.values(h.entities)) delete entity.translation_key;
  const selected = card(h,"200");
  assert.equal(selected.ids?.daily,b.daily);
  assert.equal(selected.ids?.invoice_amount,b.invoice_amount);
});

test("card and editor track late, replaced and removed states with a preloaded registry",()=>{
  const h = home();
  addMeter(h,"a","100","12");
  const initial = {...h.states};
  const b = addMeter(h,"b","200","34");
  const d = addMeter(h,"d","300","56");
  const all = h.states;
  const withMeter = ids=>({...initial,...Object.fromEntries(Object.values(ids).map(id=>[id,all[id]]))});
  const editor = new Editor();
  editor.append = ()=>{};
  editor.setConfig({});
  const c = card({...h,states:initial});
  for (const [states,extra] of [[initial,[]],[withMeter(b),["200"]],[withMeter(d),["300"]],[initial,[]]]) {
    c.hass = editor.hass = {...h,states};
    assert.equal(c.ids?.invoice_amount,extra.length?undefined:"sensor.a_veolia_compteur_100_derniere_facture_ttc");
    const choices = editor.form.schema.find(f=>f.name==="meter").selector.select.options;
    assert.deepEqual(Array.from(choices,o=>o.value),["auto","100",...extra]);
  }
});

test("month and year never plot the previous calendar period while readings lag",()=>{
  const c = Object.create(Card.prototype);
  Object.assign(c,{lang:"fr",chosen:"L",latest:"2026-12-30",today:"2027-01-02",
    rows:new Map([["2026-12-30",{L:120}]])});
  for (const tab of [2,3]) {
    c.tab = tab;
    assert.ok(c.series().every(p=>p.value==null));
  }
  c.tab = 0;
  assert.equal(c.series().at(-1).value,120);
  c.tab = 1;
  assert.ok(c.series().some(p=>p.value===120));
  c.latest = "2027-01-31";
  c.today = "2027-02-02";
  c.rows.set(c.latest,{L:240});
  c.tab = 2;
  assert.equal(c.series().length,28);
  assert.ok(c.series().every(p=>p.value==null));
  c.tab = 3;
  assert.equal(c.series()[0].value,240);
  c.tab = 2;
  c.latest = "2027-02-01";
  c.rows.set(c.latest,{L:360});
  assert.equal(c.series()[0].value,360);
});

test("local midnight updates the calendar even if entity states are unchanged",()=>{
  const h = home();
  addMeter(h,"a","100","12");
  clock.instant = "2026-12-31T22:59:00Z";
  const c = card(h,"100");
  assert.match(c.root.innerHTML,/Factures TTC · 2026/);
  clock.instant = "2026-12-31T23:01:00Z";
  c.hass = h;
  assert.match(c.root.innerHTML,/Factures TTC · 2027/);
});

function finances(fields={},schedule,language="fr",attributes={}) {
  const h=home();
  h.language=language;
  const ids=addMeter(h,"a","100","90");
  for (const [key,value] of Object.entries(fields)) {
    const id=ids[key] || `sensor.a_veolia_compteur_100_${key}`;
    h.entities[id]={device_id:"a",translation_key:key};
    h.states[id]={state:String(value),attributes:{...(key==="plan_total"?{schedule}:{}),...attributes[key]}};
  }
  return card(h,"100");
}

test("only explicit confirmations count; excluded rows remain inspectable outside totals",()=>{
  clock.instant="2026-06-15T12:00:00Z";
  const c=finances({plan_total:100,plan_paid:10,plan_progress:10,plan_end:"2026-07-14"},[
    {date:"2026-03-14",amount:10,status:"paid"},
    {date:"2026-04-14",amount:15.10,status:"unconfirmed"},
    {date:"2026-05-14",amount:14.90,status:"unexpected"},
    {date:"2026-06-14",amount:25,status:"excluded"},
    {date:"2026-07-14",amount:60,status:"upcoming"},
  ]);
  const html=c.root.innerHTML;
  assert.match(html,/Confirmés · 1\/4/);
  assert.match(html,/Sans confirmation · 2.*30,00 €/);
  assert.match(html,/À venir · 1.*60,00 €/);
  assert.match(html,/25,00 € · Hors total/);
  assert.match(html,/Dans 29 jours/);
  assert.doesNotMatch(html,/impayé|unexpected/i);
  c.setConfig({...c.cfg,compact:true});
  const mini=c.root.innerHTML;
  assert.match(mini,/Confirmés · 1\/4/);
  assert.match(mini,/Sans confirmation · 2/);
  assert.doesNotMatch(mini,/data-due|Comparaison annuelle/);
});

test("the HA calendar sets the countdown across DST and never turns a past due date into a payment",()=>{
  clock.instant="2026-03-28T22:30:00Z";
  const c=finances({plan_total:33,plan_paid:0,plan_future:33},[
    {date:"2026-03-30",amount:33,status:"upcoming"},
  ],"en");
  assert.match(c.root.innerHTML,/In 2 days/);
  clock.instant="2026-03-28T23:30:00Z";
  c.hass=c.h;
  assert.match(c.root.innerHTML,/Tomorrow/);
  clock.instant="2026-03-29T22:30:00Z";
  c.hass=c.h;
  assert.match(c.root.innerHTML,/Today/);
  clock.instant="2026-03-30T22:30:00Z";
  c.hass=c.h;
  assert.match(c.root.innerHTML,/No upcoming payment/);
  assert.match(c.root.innerHTML,/Not confirmed · 1.*33.00 €/);
  assert.match(c.root.innerHTML,/Confirmed · 0\/1/);
  assert.match(c.root.innerHTML,/Upcoming · 0.*0.00 €/);
});

test("empty, missing, invalid and unavailable schedules are distinct from a settled plan",()=>{
  const fields={plan_total:"unknown"};
  assert.match(finances(fields,[]).root.innerHTML,/Aucun échéancier/);
  for (const schedule of [undefined,{},[{date:"2026-02-31",amount:13,status:"paid"}],
    [{date:"2026-02-01",amount:"<script>",status:"paid"}]]) {
    const html=finances(fields,schedule).root.innerHTML;
    assert.match(html,/Échéancier indisponible/);
    assert.doesNotMatch(html,/Aucun échéancier|data-due|<script>/);
  }
  const past=[{date:"2026-01-03",amount:25,status:"paid"}];
  assert.match(finances({plan_total:25,plan_paid:25},past).root.innerHTML,/Aucun prélèvement prévu/);
  assert.doesNotMatch(finances({plan_total:"unavailable"},past).root.innerHTML,/25,00 €/);
});

test("annual totals are compared separately; missing records, credits and zero baselines have no percent",()=>{
  clock.instant="2026-07-04T10:00:00Z";
  const attrs={
    invoiced_year:{reliability:"confirmed",reference_year:2025,reference_total:100,periods:1},
    billed_year:{reliability:"estimated",reference_year:2025,reference_total:10,periods:1},
  };
  const c=finances({invoiced_year:120,invoiced_previous_year:250,billed_year:8,billed_previous_year:30},
    undefined,"fr",attrs);
  assert.match(c.root.innerHTML,/250,00 €/);
  assert.match(c.root.innerHTML,/À périodes comparables<br>2025 · 100,00 €/);
  assert.match(c.root.innerHTML,/À périodes comparables · Estimé<br>2025 · 10 m³/);
  assert.match(c.root.innerHTML,/↗ \+20,0 %/);
  assert.match(c.root.innerHTML,/↘ -20,0 %/);
  assert.match(c.root.innerHTML,/Pourquoi ces tirets/);
  for(const [now,before] of [[0,0],[10,0],[-15,100],[10,-5],["unknown",80],[12,"unavailable"]]){
    const html=finances({invoiced_year:now,invoiced_previous_year:before},undefined,"fr",attrs).root.innerHTML;
    assert.doesNotMatch(html,/class="change"|NaN|Infinity|width:-/);
  }
  const zero=finances({invoiced_year:0,invoiced_previous_year:100,invoice_delta:0,invoice_price:3,billed_volume_delta:0},
    undefined,"fr",attrs);
  assert.match(zero.root.innerHTML,/↘ -100,0 %/);
  assert.doesNotMatch(zero.root.innerHTML,/Pourquoi ces tirets/);
});

test("ignored invoices are announced in both languages, only with a valid count",()=>{
  const show=(ignored_invoices,lang)=>finances({invoiced_year:"unknown",invoiced_previous_year:80},undefined,lang,
    {invoiced_year:{reliability:"unavailable",reason:"ignored_invoice",ignored_invoices}}).root.innerHTML;
  assert.match(show(1,"fr"),/1 facture illisible ou en double est ignorée\. Les montants/);
  assert.match(show(3,"fr"),/3 factures illisibles ou en double sont ignorées\. Les montants/);
  assert.match(show(1,"en"),/1 unreadable or duplicate invoice is ignored\. Amounts that may depend on it/);
  assert.match(show(3,"en"),/3 unreadable or duplicate invoices are ignored\. Amounts that may depend on them/);
  assert.match(show(1,"fr"),/80,00\s€/);
  for (const value of [undefined,null,0,-1,1.5,"2","<img>",Infinity]) {
    assert.doesNotMatch(show(value,"fr"),/class="note ignored"|<img>|undefined/,String(value));
  }
});

test("a temporary outage hides stale amounts, then restores Finances unless another tab was chosen",()=>{
  const c=finances();
  const up=c.h,states={...up.states};
  const id=c.ids.invoice_amount;
  c.hass={...up,states:{...states,[id]:{state:"unavailable",attributes:{}}}};
  assert.match(c.root.innerHTML,/Données financières indisponibles/);
  assert.doesNotMatch(c.root.innerHTML,/90,00/);
  delete states[id];
  c.hass={...up,states};
  assert.doesNotMatch(c.root.innerHTML,/data-period="4"/);
  c.hass=up;
  assert.match(c.root.innerHTML,/90,00 €/);
  c.hass={...up,states};
  c.action({target:{closest:()=>({dataset:{period:"1"}})},detail:1});
  c.hass=up;
  assert.equal(c.tab,1);
  assert.doesNotMatch(c.root.innerHTML,/90,00 €/);
});

test("prices, estimates, reliability and annual change render in French",()=>{
  clock.instant="2026-06-15T12:00:00Z";
  const c=finances({
    price_match:"estimated",estimated_invoice_price:4.1256,estimated_variable_price:3.2405,
    forecast_price_source:"estimated_bill",billed_price_year:4.12,
    billed_price_previous_year:3.98,billed_price_change:3.52,
  },undefined,"fr",{
    billed_price_year:{reliability:"estimated",periods:2,estimated_periods:1},
    billed_price_previous_year:{reliability:"confirmed",periods:2,estimated_periods:0},
    billed_price_change:{reliability:"estimated"},
  });
  const html=c.root.innerHTML;
  assert.match(html,/Prix de l’eau et prévisions/);
  assert.match(html,/Fiabilité du prix facturé<\/span><b class="badge warn">Estimé selon la date d’émission<\/b>/);
  assert.match(html,/Prix moyen TTC estimé<\/span><b>4,1256 €\/m³<\/b>/);
  assert.match(html,/Prix estimé hors abonnement<\/span><b>3,2405 €\/m³<\/b>/);
  assert.match(html,/Tarif des prévisions dès demain<\/span><b class="badge warn">Auto · estimation<\/b>/);
  assert.match(html,/Factures d’eau rapprochées uniquement\. Une estimation n’est pas un tarif contractuel\./);
  assert.match(html,/Prix moyen TTC par année/);
  assert.match(html,/2026<span class="priceMeta"><span class="badge warn">Estimé<\/span><\/span><\/span><b>4,1200 €\/m³<\/b>/);
  assert.match(html,/2025<span class="priceMeta"><span class="badge good">Confirmé<\/span><\/span><\/span><b>3,9800 €\/m³<\/b>/);
  assert.match(html,/Évolution annuelle<span class="priceMeta"><span class="badge warn">Estimé<\/span><\/span><\/span><b>↗ \+3,52 %<\/b>/);
  assert.doesNotMatch(html,/undefined|NaN|Infinity/);
});

test("the same financial sensors render in English",()=>{
  clock.instant="2026-06-15T12:00:00Z";
  const c=finances({
    price_match:"confirmed",estimated_invoice_price:"unknown",estimated_variable_price:3.2045,
    forecast_price_source:"confirmed_bill",billed_price_year:4.12,
    billed_price_previous_year:3.98,billed_price_change:2.5,
  },undefined,"en",{
    billed_price_year:{reliability:"confirmed"},
    billed_price_previous_year:{reliability:"confirmed"},
    billed_price_change:{reliability:"confirmed"},
  });
  const html=c.root.innerHTML;
  assert.match(html,/Water prices and forecasts/);
  assert.match(html,/Billed price reliability<\/span><b class="badge good">Confirmed by billing dates<\/b>/);
  assert.doesNotMatch(html,/Estimated average price incl\. tax/);
  assert.match(html,/Estimated price excl\. fixed fee<\/span><b>3.2045 €\/m³<\/b>/);
  assert.match(html,/Forecast price from tomorrow<\/span><b class="badge good">Auto · confirmed invoice<\/b>/);
  assert.match(html,/Matched water invoices only\. An estimate is not a contractual tariff\./);
  assert.match(html,/2026<span class="priceMeta"><span class="badge good">Confirmed<\/span><\/span><\/span><b>4.1200 €\/m³<\/b>/);
  assert.match(html,/2025<span class="priceMeta"><span class="badge good">Confirmed<\/span><\/span><\/span><b>3.9800 €\/m³<\/b>/);
  assert.match(html,/Annual price change<span class="priceMeta"><span class="badge good">Confirmed<\/span><\/span><\/span><b>↗ \+2\.50 %<\/b>/);
});

test("aggregate estimates, unavailable values and their reasons stay distinct",()=>{
  clock.instant="2026-06-15T12:00:00Z";
  const c=finances({
    price_match:"unavailable",forecast_price_source:"unknown",estimated_invoice_price:"unavailable",
    billed_price_year:"unknown",billed_price_previous_year:4.2,billed_price_change:"unknown",
  },undefined,"fr",{
    billed_price_year:{reliability:"unavailable",reason:"non_positive"},
    billed_price_previous_year:{reliability:"global_estimate",reason:"unmatched"},
    billed_price_change:{reliability:"unavailable",reason:"different_periods"},
  });
  const html=c.root.innerHTML;
  assert.match(html,/Fiabilité du prix facturé<\/span><b class="badge unknown">Indisponible<\/b>/);
  assert.match(html,/Prix moyen TTC estimé<\/span><b>—<\/b>/);
  assert.match(html,/Tarif des prévisions dès demain<\/span><b class="badge unknown">Indisponible<\/b>/);
  assert.match(html,/2026<span class="priceMeta"><span class="badge unknown">Indisponible<\/span><span class="priceReason">Avoir, montant nul ou volume nul<\/span><\/span><\/span><b>—<\/b>/);
  assert.match(html,/2025<span class="priceMeta"><span class="badge warn">Estimation globale<\/span><span class="priceReason">Facture ou période sans correspondance<\/span><\/span><\/span><b>4,2000 €\/m³<\/b>/);
  assert.match(html,/Évolution annuelle<span class="priceMeta"><span class="badge unknown">Indisponible<\/span><span class="priceReason">Périodes incomplètes ou non comparables<\/span><\/span><\/span><b>—<\/b>/);
});

test("missing attributes and untrusted metadata do not break prices or leak markup",()=>{
  clock.instant="2026-06-15T12:00:00Z";
  let html=finances({billed_price_year:4.2},undefined,"fr").root.innerHTML;
  assert.match(html,/2026<\/span><b>4,2000 €\/m³<\/b>/);
  assert.doesNotMatch(html,/priceMeta|undefined|NaN/);
  html=finances({billed_price_year:4.2,billed_price_change:0},undefined,"fr",{
    billed_price_year:{reliability:"<script>",reason:"<img>"},
    billed_price_change:{reliability:"confirmed"},
  }).root.innerHTML;
  assert.doesNotMatch(html,/<script>|<img>|undefined/);
  assert.match(html,/Évolution annuelle<span class="priceMeta"><span class="badge good">Confirmé<\/span><\/span><\/span><b>0,00 %<\/b>/);
  for (const [value,text] of [[2.5,"↗ +2,50 %"],[-1.2,"↘ -1,20 %"],[0,"0,00 %"],[-0.001,"0,00 %"],["unknown","—"]]) {
    const out=finances({billed_price_change:value}).root.innerHTML;
    assert.ok(out.includes(`<b>${text}</b>`),`${value} → ${text}`);
  }
});

test("all enum states and annual reasons have distinct FR and EN labels",()=>{
  clock.instant="2026-06-15T12:00:00Z";
  const priceStates={
    confirmed:["Confirmé par les dates de facturation","Confirmed by billing dates"],
    estimated:["Estimé selon la date d’émission","Estimated from issue date"],
    no_period:["Période manquante ou incomplète","Missing or incomplete period"],
    no_volume:["Volume facturé nul","Zero billed volume"],
    no_invoice:["Facture indisponible","Invoice unavailable"],
    ambiguous:["Plusieurs rapprochements possibles","Multiple possible matches"],
    conflict:["Dates incompatibles","Conflicting dates"],
    credit:["Avoir ou montant nul","Credit or zero amount"],
    outside_window:["Émission hors du délai de sept jours","Issued outside the seven-day window"],
  };
  const forecastStates={
    manual:["Tarif manuel","Manual tariff"],no_base:["Base manquante","Missing base tariff"],
    no_match:["Manuel · non rapproché","Manual · no match"],
    missing_fee:["Manuel · abonnement requis","Manual · fee required"],
    invalid_rate:["Manuel · prix invalide","Manual · invalid price"],
    stale:["Manuel · facture ancienne","Manual · old invoice"],
    dated:["Manuel · tarif daté","Manual · dated tariff"],
    confirmed_bill:["Auto · facture confirmée","Auto · confirmed invoice"],
    estimated_bill:["Auto · estimation","Auto · estimated match"],
  };
  const reasons={
    no_data:["Aucune période disponible","No periods available"],
    unmatched:["Facture ou période sans correspondance","Unmatched invoice or period"],
    ignored_invoice:["Facture ignorée, résultats incomplets","Ignored invoice, incomplete results"],
    ambiguous:["Correspondances multiples ou périodes qui se chevauchent","Multiple matches or overlapping periods"],
    invalid_dates:["Dates incohérentes ou futures","Inconsistent or future dates"],
    non_positive:["Avoir, montant nul ou volume nul","Credit, zero amount or zero volume"],
    missing_average:["Une moyenne annuelle manque","Missing annual average"],
    missing_totals:["Totaux annuels manquants ou inutilisables","Missing or unusable annual totals"],
    different_periods:["Périodes incomplètes ou non comparables","Incomplete or non-comparable periods"],
  };
  for (const [i,lang] of [[0,"fr"],[1,"en"]]) {
    for (const [state,text] of Object.entries(priceStates)) {
      const kind=state==="confirmed"?"good":state==="estimated"?"warn":"unknown";
      const html=finances({price_match:state},undefined,lang).root.innerHTML;
      assert.ok(html.includes(`<b class="badge ${kind}">${text[i]}</b>`),`${lang} price_match ${state}`);
    }
    for (const [state,text] of Object.entries(forecastStates)) {
      const kind=state==="confirmed_bill"?"good":state==="estimated_bill"?"warn":"unknown";
      const html=finances({forecast_price_source:state},undefined,lang).root.innerHTML;
      assert.ok(html.includes(`<b class="badge ${kind}">${text[i]}</b>`),`${lang} forecast_price_source ${state}`);
    }
    for (const [reason,text] of Object.entries(reasons)) {
      const html=finances({billed_price_year:"unknown"},undefined,lang,{
        billed_price_year:{reliability:"unavailable",reason},
      }).root.innerHTML;
      assert.ok(html.includes(`<span class="priceReason">${text[i]}</span>`),`${lang} reason ${reason}`);
    }
  }
});

test("older integrations without the new price sensors keep the previous Finances view",()=>{
  clock.instant="2026-06-15T12:00:00Z";
  const c=finances({invoice_amount:90,invoice_price:4.2,invoiced_year:432.6,invoiced_previous_year:459.2});
  const html=c.root.innerHTML;
  assert.match(html,/Dernière facture TTC/);
  assert.match(html,/Prix moyen TTC/);
  assert.match(html,/Comparaison annuelle/);
  assert.doesNotMatch(html,/Prix de l’eau et prévisions|Prix moyen TTC par année|Fiabilité du prix facturé|data-more="price_match"|data-more="billed_price_year"/);
  assert.doesNotMatch(html,/undefined|NaN|Infinity/);
});

test("partial price sensors render independently and invalid values stay unknown",()=>{
  clock.instant="2026-06-15T12:00:00Z";
  let html=finances({billed_price_change:2.5}).root.innerHTML;
  assert.match(html,/Prix moyen TTC par année/);
  assert.doesNotMatch(html,/Prix de l’eau et prévisions/);
  assert.match(html,/Évolution annuelle<\/span><b>↗ \+2,50 %<\/b>/);
  html=finances({estimated_invoice_price:"oops",estimated_variable_price:"Infinity",price_match:"bogus"}).root.innerHTML;
  assert.match(html,/Prix moyen TTC estimé<\/span><b>—<\/b>/);
  assert.match(html,/Prix estimé hors abonnement<\/span><b>—<\/b>/);
  assert.match(html,/Fiabilité du prix facturé<\/span><b class="badge unknown">—<\/b>/);
  assert.doesNotMatch(html,/oops|Infinity|bogus|NaN/);
});

test("compact finances keep to the essentials and the full view shows prices",()=>{
  clock.instant="2026-06-15T12:00:00Z";
  const c=finances({price_match:"estimated",estimated_invoice_price:4.1256,billed_price_year:4.12,billed_price_change:3.5},undefined,"fr",{
    billed_price_year:{reliability:"confirmed"},billed_price_change:{reliability:"confirmed"},
  });
  c.setConfig({...c.cfg,compact:true});
  assert.doesNotMatch(c.root.innerHTML,/Prix de l’eau et prévisions|Prix moyen TTC par année/);
  assert.match(c.root.innerHTML,/Dernière facture TTC/);
  c.action({detail:1,target:{closest:()=>({dataset:{action:"layout"}})}});
  assert.match(c.root.innerHTML,/Prix de l’eau et prévisions/);
  assert.match(c.root.innerHTML,/Prix moyen TTC par année/);
  assert.match(c.root.innerHTML,/estimation n’est pas un tarif contractuel/);
});

test("new financial suffixes resolve without translation keys in both languages",()=>{
  const sensors={
    estimated_invoice_price:["prix_moyen_ttc_estime_abonnement_inclus","estimated_average_price_including_tax_and_fixed_fee"],
    estimated_variable_price:["prix_ttc_estime_hors_abonnement","estimated_price_including_tax_excluding_fixed_fee"],
    price_match:["fiabilite_du_prix_facture","billed_price_reliability"],
    forecast_price_source:["tarif_des_previsions_a_partir_de_demain","forecast_pricing_from_tomorrow"],
    billed_price_year:["prix_moyen_ttc_des_periodes_terminees_cette_annee","average_price_including_tax_for_periods_ending_this_year"],
    billed_price_previous_year:["prix_moyen_ttc_des_periodes_terminees_lannee_precedente","average_price_including_tax_for_periods_ending_last_year"],
    billed_price_change:["evolution_annuelle_du_prix_moyen_ttc_a_periodes_comparables","annual_change_in_average_price_including_tax_for_comparable_periods"],
  };
  for (const index of [0,1]) {
    const h=home();
    addMeter(h,"a","100","90");
    const expected={};
    for (const [key,variants] of Object.entries(sensors)) {
      const id=`sensor.a_veolia_compteur_100_${variants[index]}`;
      expected[key]=id;
      h.entities[id]={device_id:"a"};
      h.states[id]={state:"1",attributes:{}};
    }
    const c=card(h,"100");
    for (const [key,id] of Object.entries(expected)) assert.equal(c.ids?.[key],id,`${index} ${key}`);
  }
});

test("privacy mode suppresses finance, tariffs, costs and vacation on every tab",()=>{
  const c=finances({daily_cost:11.5,monthly_cost:51,water_price:4.3,away_usage:"on",high_usage:"on"});
  assert.match(c.root.innerHTML,/90,00/);
  for (const compact of [false,true]) {
    for (const period of ["finances","day","week","month","year"]) {
      c.setConfig({...c.cfg,compact,period,unit:"€",privacy:true});
      assert.doesNotMatch(c.root.innerHTML,/€|Finances|Vacances|water_price|_cost|away_usage|data-period="4"/);
      assert.match(c.root.innerHTML,/data-more="high_usage"/);
      assert.notEqual(c.chosen,"€");
    }
  }
  c.setConfig({...c.cfg,period:"finances",privacy:false});
  assert.match(c.root.innerHTML,/90,00/);
});

test("enabling privacy ignores pending cost history and only requests water",async()=>{
  const c=finances();
  const water="veolia_compteur:eau_100",cost="veolia_compteur:cout_100";
  c.h.states[c.ids.daily].attributes.date_releve="2026-06-14";
  const requests=[];
  c.h.callWS=({statistic_ids})=>new Promise(resolve=>requests.push({ids:[...statistic_ids],resolve}));
  c.setConfig({...c.cfg,period:"day",unit:"€"});
  c.setConfig({...c.cfg,privacy:true});
  assert.deepEqual(requests.map(r=>r.ids),[[water,cost],[water]]);
  const row={start:Date.parse("2026-06-14T12:00Z"),state:40};
  requests[1].resolve({[water]:[row],[cost]:[row]});
  await new Promise(resolve=>setImmediate(resolve));
  requests[0].resolve({[cost]:[row]});
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(c.rows.get("2026-06-14").L,40);
  assert.equal(c.rows.get("2026-06-14")["€"],undefined);
});

test("finance and refresh require a matching device and reject other platforms",()=>{
  const h=home(),ids=addMeter(h,"a","100","90");
  const button="button.veolia_compteur_100_refresh_readings";
  h.states[button]={state:"unknown",attributes:{}};
  for (const info of [{},{device_id:"b"},{device_id:"a",platform:"other"}]) {
    h.entities[button]=info;
    h.entities[ids.invoice_amount]=info;
    const c=card(h,"100");
    assert.equal(c.ids.refresh,undefined);
    assert.equal(c.ids.invoice_amount,undefined);
  }
  const owner={device_id:"a",platform:"veolia_compteur"};
  h.entities[button]=owner;
  h.entities[ids.invoice_amount]=owner;
  const c=card(h,"100");
  assert.equal(c.ids.refresh,button);
  assert.equal(c.ids.invoice_amount,ids.invoice_amount);
  h.entities={};
  c.hass=h;
  assert.ok(c.ids.daily);
  assert.equal(c.ids.refresh,undefined);
  assert.equal(c.ids.invoice_amount,undefined);
});

test("converted HA water units keep readings, thresholds, costs and summaries consistent",()=>{
  clock.instant="2026-06-15T12:00:00Z";
  const c=finances({daily:0.12,index:12345,weekly:870,previous_week:1000,monthly:2000,
    forecast_month:4,yearly:10000,forecast_year:20000,daily_cost:0.52,high_usage:"on"},undefined,"fr",{
    daily:{unit_of_measurement:"m³",date_releve:"2026-06-14"},
    high_usage:{seuil_l:150},index:{unit_of_measurement:"L"},
    weekly:{unit_of_measurement:"L"},previous_week:{unit_of_measurement:"L"},
    monthly:{unit_of_measurement:"L"},forecast_month:{unit_of_measurement:"m³"},
    yearly:{unit_of_measurement:"L"},forecast_year:{unit_of_measurement:"L"},
  });
  c.setConfig({...c.cfg,period:"day"});
  assert.match(c.root.innerHTML,/>120 <span>L/);
  assert.match(c.root.innerHTML,/80 %/);
  assert.match(c.root.innerHTML,/0,52 €/);
  assert.match(c.root.innerHTML,/12,345 m³/);
  assert.match(c.root.innerHTML,/2,000 m³/);
  c.setConfig({...c.cfg,period:"week"});
  assert.match(c.root.innerHTML,/>0,870 <span>m³/);
  assert.match(c.root.innerHTML,/87 %/);
  c.setConfig({...c.cfg,period:"year",unit:"L"});
  assert.match(c.root.innerHTML,/>10\s000 <span>L/);
  assert.match(c.root.innerHTML,/50 %/);
  assert.match(c.root.innerHTML,/20,000 m³/);
});

test("US water units convert once and unknown units never appear as litres",()=>{
  for (const [unit,litres] of [["gal",3.785411784],["ft³",28.316846592],["CCF",2831.6846592],["MCF",28316.846592]]) {
    const c=finances({daily:1},undefined,"en",{daily:{unit_of_measurement:unit}});
    assert.equal(c.num("daily"),litres);
  }
  assert.equal(finances({daily:1},undefined,"fr",{daily:{unit_of_measurement:"unknown"}}).num("daily"),null);
  assert.equal(finances({daily:0}).num("daily"),0);
});

test("month and year hide stale totals and forecasts across local midnight",()=>{
  for (const [day,next] of [["2026-06-30","2026-07-01"],["2026-12-31","2027-01-01"]]) {
    clock.instant=day+"T19:00:00Z";
    const attrs={mois_reference:day.slice(0,7)};
    const c=finances({monthly:7.45,monthly_cost:29.8,forecast_month:8,forecast_month_cost:32,
      yearly:80,yearly_cost:320,forecast_year:144,monthly_change:10,daily:120},undefined,"fr",
      {monthly:attrs,yearly:attrs,daily:{date_releve:day}});
    c.setConfig({...c.cfg,period:"month"});
    assert.match(c.root.innerHTML,/7,450/);
    clock.instant=day+"T23:30:00Z";
    c.hass=c.h;
    assert.equal(c.today,next);
    for (const period of ["month","year","day"]) {
      c.setConfig({...c.cfg,period});
      assert.doesNotMatch(c.root.innerHTML,/7,450|29,80|8,000|32,00|80,000|320,00|144,000|10,00 %/);
      if (period==="day") assert.match(c.root.innerHTML,/>120 <span>L/);
      else assert.match(c.root.innerHTML,/En attente du cumul Veolia/);
    }
    const id=c.ids.monthly;
    c.hass={...c.h,states:{...c.h.states,[id]:{state:"0",attributes:{mois_reference:next.slice(0,7)}}}};
    c.setConfig({...c.cfg,period:"month"});
    assert.match(c.root.innerHTML,/>0,000 <span>m³/);
  }
});

test("older integrations use last sync or reading day to reject prior month data",()=>{
  clock.instant="2026-07-01T10:00:00Z";
  const attrs={daily:{date_releve:"2026-06-30"}};
  for (const sync of [undefined,"2026-06-30T14:00:00Z","2026-06-30T23:00:00Z"]) {
    const c=finances({daily:120,monthly:7.45,last_sync:sync},undefined,"fr",attrs);
    c.setConfig({...c.cfg,period:"month"});
    assert.equal(c.num("monthly"),sync?.includes("23:00")?7.45:null);
  }
});

test("missing months are named in the annual view in both languages",()=>{
  clock.instant="2026-03-04T10:00:00Z";
  for (const lang of ["fr","en"]) {
    const c=finances({yearly:"unknown",monthly:0.4},undefined,lang,
      {yearly:{mois_reference:"2026-03",mois_manquants:[2]}});
    c.setConfig({...c.cfg,period:"year"});
    assert.match(c.root.innerHTML,lang==="fr"?/Cumuls Veolia manquants · févr/:/Missing Veolia totals · Feb/);
    assert.equal(c.num("monthly"),0.4);
  }
});

test("unmatched, older, malformed or stale yearly references cannot produce misleading percentages",()=>{
  clock.instant="2026-07-05T10:00:00Z";
  const meta={reference_year:2025,reference_total:100,reliability:"confirmed",periods:1};
  for (const attrs of [{},{reference_year:2025},{...meta,reference_year:2024},
    {...meta,reference_total:0},{...meta,reference_total:Infinity},{...meta,reference_total:"<img>"},
    {...meta,reliability:"unavailable"},{...meta,periods:0}]) {
    const html=finances({invoiced_year:120,invoiced_previous_year:250,billed_price_change:150},undefined,"en",{
      invoiced_year:attrs,billed_price_change:{reliability:"global_estimate"},
    }).root.innerHTML;
    assert.doesNotMatch(html,/class="change"|<img>|150\.00 %/);
    assert.match(html,/Missing or non-comparable periods/);
    assert.match(html,/250\.00 €/);
  }
});

test("registered meters skip full state scans and rebuild after a registry replacement",()=>{
  const h=home();
  const ids=addMeter(h,"a","100","12");
  let scans=0;
  const states=()=>new Proxy({...h.states},{ownKeys(t){scans++;return Reflect.ownKeys(t)}});
  const c=card({...h,states:states()});
  const before=scans;
  for(let i=0;i<100;i++) c.hass={...h,states:states()};
  assert.equal(scans,before);
  h.states[ids.invoice_amount]={state:"24",attributes:{}};
  c.hass={...h,states:states()};
  assert.match(c.root.innerHTML,/24,00 €/);
  assert.equal(scans,before);
  h.entities={...h.entities};
  addMeter(h,"b","200","30");
  c.hass={...h,states:states()};
  assert.equal(c.groups.size,2);
  assert.equal(c.ids,undefined);
});

test("without a registry new state-only meters are discovered without publishing invoices",()=>{
  const h=home();
  addMeter(h,"a","100","12");
  const c=card({...h,entities:undefined});
  assert.ok(c.ids.daily);
  assert.equal(c.ids.invoice_amount,undefined);
  addMeter(h,"b","200","18");
  c.hass={...h,entities:undefined};
  assert.equal(c.groups.size,2);
  assert.equal(c.ids,undefined);
});

function refreshCard(attrs={}) {
  clock.instant="2026-06-15T12:00:00Z";
  const c=finances({last_sync:"2026-06-15T11:58:00Z",next_sync:"2026-06-16T08:30:00Z",
    history_gaps:2},undefined,"fr",{last_sync:attrs,history_gaps:{dates:["2026-05-01","2026-06-09","<img>"]}});
  const id="button.veolia_compteur_100_refresh_readings";
  c.h.entities={...c.h.entities,[id]:{device_id:"a",translation_key:"refresh",platform:"veolia_compteur"}};
  c.h.states[id]={state:"unknown",attributes:{}};
  c.setConfig({...c.cfg,period:"day"});
  return c;
}

test("sync metadata uses HA local time, dates are filtered and cooldown avoids network calls",async()=>{
  const c=refreshCard({sync_status:"ok",manual_available_at:"2026-06-15T12:03:00Z"});
  let calls=0;
  c.h.callService=async()=>{calls++};
  assert.match(c.root.innerHTML,/Prochaine synchronisation prévue.*10:30/);
  assert.match(c.root.innerHTML,/Dernière synchronisation réussie.*13:58/);
  assert.match(c.root.innerHTML,/1 mai · 9 juin/);
  assert.match(c.root.innerHTML,/data-more="history_gaps".*2 jours sans relevé/);
  assert.doesNotMatch(c.root.innerHTML,/Historique et total Veolia différents/);
  assert.doesNotMatch(c.root.innerHTML,/<img>/);
  await c.refresh();
  assert.equal(calls,0);
  assert.match(c.message,/Nouvel essai possible.*14:03:00/);
  clock.instant="2026-06-15T12:04:00Z";
  await c.refresh();
  assert.equal(calls,1);
  assert.equal(c.message,"Demande envoyée");
  c.h.callService=async()=>{c.h.states[c.ids.last_sync].state="2026-06-15T12:04:00Z"};
  await c.refresh();
  assert.equal(c.message,"Synchronisation réussie");
});

test("reconnect, service errors and waiting never show raw error payloads",async()=>{
  const c=refreshCard({sync_status:"reauth"});
  let called=false;
  c.h.callService=async()=>{called=true};
  await c.refresh();
  assert.equal(called,false);
  assert.match(c.root.innerHTML,/Reconnectez Veolia/);
  const x=refreshCard();
  for (const [error,text] of [
    [{translation_key:"refresh_wait",translation_placeholders:{seconds:"31"}},/Réessayez dans 31 s/],
    [{translation_key:"refresh_busy"},/en cours/],
    [{code:"unauthorized"},/accès/],
    [{translation_key:"refresh_wait",translation_placeholders:{seconds:"<img>"}},/Échec/],
  ]) {
    x.h.callService=async()=>{throw {translation_domain:"veolia_compteur",message:"private",...error}};
    await x.refresh();
    assert.match(x.root.innerHTML,text);
    assert.doesNotMatch(x.root.innerHTML,/private|<img>/);
  }
  assert.match(refreshCard({sync_status:"failed"}).root.innerHTML,/Échec de la synchronisation/);
});

test("a pending refresh cannot overwrite the next meter's feedback",async()=>{
  const c=refreshCard();
  let resolve;
  c.h.callService=()=>new Promise(done=>{resolve=done});
  const pending=c.refresh();
  c.setConfig({...c.cfg,meter:"200"});
  resolve();
  await pending;
  assert.equal(c.message,"");
  assert.equal(c.busy,false);
});

test("chart has a round scale, daily values and an average of complete bars",async()=>{
  const {c,settled}=browsing(0,daysFrom("2025-11-20",207,[330,1.5]));
  const box={querySelector:()=>({addEventListener(){}})};
  await settled();
  c.root.querySelector=selector=>selector===".graph"?box:null;
  const draw=tab=>{c.tab=tab;c.renderChart();return box.innerHTML;};
  c.chosen="L";
  assert.match(draw(0),/<span>400<\/span><span>200<\/span><span>0<\/span>/);
  assert.equal(box.innerHTML.match(/<em>330<\/em>/g).length,7);
  assert.match(box.innerHTML,/Moyenne 330\sL/);
  // The dashed line already gives the reference for a week.
  assert.doesNotMatch(draw(1),/Moyenne/);
  c.chosen="m³";
  assert.doesNotMatch(draw(2),/<em>/);
  // June is still running: January to May only.
  assert.match(draw(3),/Moyenne 9,966\sm³/);
  c.past="2025-12-31";
  // One complete month is not an average.
  assert.doesNotMatch(draw(3),/Moyenne/);
});

test("chart distinguishes missing volume, actual zero, partial cost and dates after the reading",()=>{
  const c=refreshCard();
  c.latest="2026-06-10";
  c.rows=new Map([["2026-06-08",{L:0,"€":0}],["2026-06-09",{"€":0.1}],["2026-06-10",{L:150,"€":0.6}]]);
  c.tab=1;
  const box={querySelector:()=>({addEventListener(){}})};
  c.root.querySelector=()=>box;
  c.chosen="L";
  c.renderChart();
  assert.match(box.innerHTML,/class="zero"/);
  assert.match(box.innerHTML,/Sans relevé · 1/);
  assert.match(box.innerHTML,/class="future"/);
  c.chosen="€";
  c.renderChart();
  assert.match(box.innerHTML,/Part fixe seule/);
  assert.match(box.innerHTML,/Données partielles · 1/);
  c.rows.get("2026-06-08")["€"]=null;
  c.renderChart();
  assert.match(box.innerHTML,/Coût indisponible · 1/);
  assert.doesNotMatch(box.innerHTML,/Sans relevé · 1/);
  c.tab=3;
  c.renderChart();
  assert.match(box.innerHTML,/class="incomplete"/);
  c.tab=2;
  c.today="2026-07-01";
  c.renderChart();
  assert.match(box.innerHTML,/En attente du premier relevé/);
  assert.doesNotMatch(box.innerHTML,/data-action="retry"/);
  c.historyError=true;
  c.renderChart();
  assert.match(box.innerHTML,/Impossible de lire.*data-action="retry"/);
});

test("weekly detail compares matching weekdays and flags incomplete historical costs",()=>{
  const c=refreshCard();
  c.latest="2026-06-08";
  c.rows=new Map([["2026-06-01",{L:0,"€":0.1}],["2026-06-08",{L:150,"€":0.6}]]);
  c.tab=1;
  const box={querySelector:()=>({addEventListener(){}})};
  c.root.querySelector=()=>box;
  c.chosen="L";
  c.renderChart();
  assert.match(box.innerHTML,/150\sL\nSemaine précédente · 0\sL/);
  c.chosen="€";
  delete c.rows.get("2026-06-01").L;
  c.renderChart();
  assert.ok(box.innerHTML.includes("Semaine précédente · 0,10 € · "+c.t.partial));
  c.rows.delete("2026-06-01");
  c.renderChart();
  assert.doesNotMatch(box.innerHTML,/Semaine précédente/);
});

function browsing(tab,rows,language="fr") {
  const h={...home(),language};
  const ids=addMeter(h,"a","100","12");
  h.states[ids.daily].attributes.date_releve="2026-06-14";
  const c=card(h,"100");
  const requests=[];
  c.h.callWS=async query=>{
    requests.push(query);
    const since=query.start_time.slice(0,10);
    return Object.fromEntries(query.statistic_ids.map(id=>[id,Object.entries(rows).filter(([d])=>d>=since)
      .map(([d,[L,cost]])=>({start:d+"T10:00:00Z",state:id.includes(":cout_")?cost:L})).filter(r=>r.state!=null)]));
  };
  c.action({detail:1,target:{closest:()=>({dataset:{period:String(tab)}})}});
  const press=dataset=>c.action({detail:1,target:{closest:()=>({dataset})}});
  return {c,press,requests,settled:()=>new Promise(resolve=>setImmediate(resolve))};
}
const daysFrom=(start,count,value)=>Object.fromEntries(Array.from({length:count},(_,i)=>
  [new Date(Date.parse(start)+864e5*i).toISOString().slice(0,10),value]));

test("arrows browse past months from daily statistics and stop at the first reading",async()=>{
  const rows=daysFrom("2025-11-20",207,[100,0.5]);
  delete rows["2025-12-07"];
  const {c,press,requests,settled}=browsing(2,rows);
  await settled();
  assert.match(c.root.innerHTML,/data-step="1"[^>]*disabled/);
  assert.equal(requests.at(-1).start_time,"2024-12-31T00:00:00Z");
  press({step:"-1"});
  await settled();
  assert.equal(requests.at(-1).start_time,"2000-01-01T00:00:00Z");
  assert.match(c.root.innerHTML,/mai 2026/);
  assert.match(c.root.innerHTML,/3,100 <span>m³/);
  assert.match(c.root.innerHTML,/15,50\s€/);
  assert.doesNotMatch(c.root.innerHTML,/class="summary"|sans relevé/);
  const count=requests.length;
  for (let i=0;i<5;i++) press({step:"-1"});
  assert.match(c.root.innerHTML,/décembre 2025.*?1 jour sans relevé.*?3,000 <span>m³/s);
  press({step:"-1"});
  // The meter's first month starts at its first reading, without false gaps.
  assert.match(c.root.innerHTML,/novembre 2025/);
  assert.match(c.root.innerHTML,/1,100 <span>m³/);
  assert.doesNotMatch(c.root.innerHTML,/sans relevé/);
  assert.match(c.root.innerHTML,/data-step="-1"[^>]*disabled/);
  assert.equal(c.series().filter(p=>p.future).length,19);
  assert.equal(requests.length,count);
  press({action:"now"});
  assert.equal(c.past,null);
  assert.match(c.root.innerHTML,/juin 2026/);
});

test("past days, weeks and years use whole calendar periods and return to the present",async()=>{
  for (const [tab,back,text,volume] of [
    [0,"2026-06-13",/13 juin/,/100 <span>L/],[1,"2026-06-07",/1 juin – 7 juin/,/0,700 <span>m³/],
    [3,"2025-12-31",/>2025</,/36,500 <span>m³/],
  ]) {
    const {c,press,settled}=browsing(tab,daysFrom("2025-01-01",530,[100,0.5]));
    await settled();
    press({step:"-1"});
    await settled();
    assert.equal(c.past,back);
    assert.match(c.root.innerHTML,text);
    assert.match(c.root.innerHTML,volume);
    press({step:"1"});
    assert.equal(c.past,null);
    press({step:"-1"});
    press({period:"2"});
    assert.equal(c.past,null);
  }
});

test("past periods never show costs in privacy mode, compact card included",async()=>{
  const {c,press,requests,settled}=browsing(2,daysFrom("2026-01-01",165,[100,0.5]),"en");
  c.setConfig({...c.cfg,period:"month",privacy:true});
  press({step:"-1"});
  await settled();
  assert.match(c.root.innerHTML,/May 2026/);
  assert.doesNotMatch(c.root.innerHTML,/€/);
  assert.deepEqual(Array.from(requests.at(-1).statistic_ids),["veolia_compteur:eau_100"]);
  c.setConfig({...c.cfg,compact:true});
  assert.match(c.root.innerHTML,/May 2026/);
  assert.match(c.root.innerHTML,/data-step="-1"/);
  assert.doesNotMatch(c.root.innerHTML,/€/);
  press({action:"now"});
  assert.equal(c.past,null);
});

test("a suspected leak opens every tab and layout, and only then",()=>{
  for (const compact of [false,true]) {
    for (const period of ["day","week","month","year","finances"]) {
      const c=finances({suspected_leak:"on"});
      c.setConfig({...c.cfg,compact,period});
      assert.equal(c.root.innerHTML.match(/data-more="suspected_leak"/g).length,1);
      assert.match(c.root.innerHTML,/class="alarm"[^]*Fuite suspectée[^]*Vérifiez robinets/);
      const calm=finances({suspected_leak:"off"});
      calm.setConfig({...calm.cfg,compact,period});
      assert.doesNotMatch(calm.root.innerHTML,/class="alarm"/);
    }
  }
  assert.match(finances({suspected_leak:"on"},undefined,"en").root.innerHTML,/Suspected leak[^]*Check taps/);
});

test("compact layout shows only active alerts and leaves out the meter details",()=>{
  const c=finances({suspected_leak:"off",high_usage:"off"});
  c.setConfig({...c.cfg,compact:true,period:"day"});
  assert.doesNotMatch(c.root.innerHTML,/class="(status|drop|gauge|foot|meter|summary)"/);
  assert.match(c.root.innerHTML,/class="graph"/);
  const high=finances({suspected_leak:"off",high_usage:"on"});
  high.setConfig({...high.cfg,compact:true,period:"day"});
  assert.match(high.root.innerHTML,/class="chip bad" data-more="high_usage"/);
});

test("month and year show their total once, next to the forecast",()=>{
  const c=finances({monthly:7,yearly:70,forecast_month:9,forecast_year:90});
  for (const [period,total,text] of [["month","7,000","Fin de mois"],["year","70,000","Fin d’année"]]) {
    c.setConfig({...c.cfg,period});
    assert.equal(c.root.innerHTML.split(total).length-1,1);
    assert.match(c.root.innerHTML,new RegExp(text));
  }
  c.setConfig({...c.cfg,period:"day"});
  assert.match(c.root.innerHTML,/Ce mois[^]*7,000\sm³/);
});

test("finance panels start folded on narrow cards and open on wide ones",()=>{
  const fields={plan_total:20,plan_paid:10,plan_end:"2026-07-14",invoiced_year:5,last_payment:10,last_payment_date:"2026-06-01"};
  const plan=[{date:"2026-06-01",amount:10,status:"paid"},{date:"2026-07-14",amount:10,status:"upcoming"}];
  const c=finances(fields,plan,"fr",{invoiced_year:{ignored_invoices:2}});
  const open=()=>c.root.innerHTML.match(/(?<=data-fold="fold-)\w+(?=" open)/g);
  // The warning stays visible while its panel is folded.
  assert.match(c.root.innerHTML,/panel billing"><small class="note ignored">/);
  assert.match(c.root.innerHTML,/<summary><span>Dernière facture TTC<\/span><b >90,00\s€/);
  assert.match(c.root.innerHTML,/<details class="schedule"[^]*Fin du plan/);
  assert.deepEqual(Array.from(open()),["plan"]);
  c.clientWidth=900;
  c.render();
  assert.deepEqual(Array.from(open()),["plan","billing","annual"]);
});

test("layout and folded sections are remembered for one configuration only",()=>{
  const saved=new Map();
  context.localStorage={getItem:k=>saved.get(k) ?? null,setItem:(k,v)=>saved.set(k,v)};
  try {
    const c=finances();
    const tap=dataset=>c.action({detail:1,target:{closest:()=>({dataset})}});
    const fold=(key,open)=>c.action({preventDefault(){},target:{closest:s=>s==="summary"?{parentElement:{dataset:{fold:key},open}}:null}});
    c.setConfig({...c.cfg,period:"day"});
    assert.match(c.root.innerHTML,/data-fold="fold-chart" open/);
    fold("fold-chart",true);
    tap({unit:"1"});
    assert.match(c.root.innerHTML,/data-fold="fold-chart" >/);
    tap({action:"layout"});
    assert.match(c.root.className,/compact/);
    assert.match(c.root.innerHTML,/Passer en vue complète/);
    const again=finances();
    again.setConfig({...c.cfg});
    assert.match(again.root.className,/compact/);
    again.action({detail:1,target:{closest:()=>({dataset:{action:"layout"}})}});
    assert.doesNotMatch(again.root.className,/compact/);
    assert.match(again.root.innerHTML,/data-fold="fold-chart" >/);
    again.setConfig({...c.cfg,title:"Maison"});
    assert.match(again.root.innerHTML,/data-fold="fold-chart" open/);
    for (const broken of ["null","[","{\"open\":3,\"compact\":\"yes\"}"]) {
      for (const key of saved.keys()) saved.set(key,broken);
      again.setConfig({...c.cfg});
      assert.doesNotMatch(again.root.className,/compact/);
      assert.match(again.root.innerHTML,/data-fold="fold-chart" open/);
    }
    context.localStorage={getItem(){throw new Error("blocked");},setItem(){throw new Error("blocked");}};
    again.setConfig({...c.cfg});
    again.action({detail:1,target:{closest:()=>({dataset:{action:"layout"}})}});
    assert.match(again.root.className,/compact/);
  } finally {
    delete context.localStorage;
  }
});

test("the Home Assistant look is a choice and the current look stays the default",()=>{
  const c=finances();
  for (const [theme,expected] of [["auto","light"],["dark","dark"],["home-assistant","dark native"]]) {
    c.h={...c.h,themes:{darkMode:theme==="home-assistant"}};
    c.setConfig({...c.cfg,theme});
    assert.equal(c.root.className,expected);
  }
});

test("daily bars above the current threshold are flagged, never in the past, in euros or per year",async()=>{
  const {c,press,settled}=browsing(1,{...daysFrom("2025-06-01",379,[100,0.5]),"2026-06-10":[151,0.7],"2026-06-11":[150,0.7]});
  c.h.entities["binary_sensor.high"]={device_id:"a",translation_key:"high_usage"};
  c.h.states["binary_sensor.high"]={state:"off",attributes:{seuil_l:150}};
  c.ids.high_usage="binary_sensor.high";
  const box={querySelector:()=>({addEventListener(){}})};
  await settled();
  const query=c.root.querySelector;
  const chart=()=>{ c.root.querySelector=()=>box; c.renderChart(); c.root.querySelector=query; return box.innerHTML; };
  for (const unit of ["L","m³"]) {
    c.chosen=unit;
    assert.equal(chart().match(/<i class="[^"]*over"/g).length,1);
    assert.match(chart(),/class="limit"/);
    assert.match(chart(),/10 juin · [^"]*au-dessus du seuil actuel/);
  }
  c.h.states["binary_sensor.high"].attributes.seuil_l=900;
  assert.doesNotMatch(chart(),/class="limit"/,"a distant threshold must not flatten the bars");
  c.h.states["binary_sensor.high"].attributes.seuil_l=90;
  c.chosen="€";
  assert.doesNotMatch(chart(),/over"|class="limit"/);
  c.unit="L";
  press({step:"-1"});
  await settled();
  assert.doesNotMatch(chart(),/over"|class="limit"/);
  press({period:"3"});
  assert.doesNotMatch(chart(),/over"|class="limit"/);
});

test("month and year compare with the same period one year earlier",async()=>{
  const {c,settled}=browsing(2,{...daysFrom("2025-05-10",36,[200,1]),...daysFrom("2025-06-15",365,[100,0.5])});
  await settled();
  let data=c.series();
  assert.equal(data[0].previous,0.2);
  assert.equal(data[20].previous,0.1);
  c.tab=3;
  data=c.series();
  assert.equal(data[3].previous,null);
  assert.equal(data[4].previousPartial,true,"May 2025 starts on the 10th");
  assert.equal(data[5].previousPartial,false);
  assert.equal(data[5].running,true);
  c.latest=c.past="2028-02-29";
  c.tab=2;
  assert.equal(c.series()[28].previous,null,"29 February has no counterpart");
});

test("a bar opens its month then its day, and the tabs lead back",async()=>{
  const {c,press,settled}=browsing(3,daysFrom("2025-01-01",530,[100,0.5]));
  await settled();
  const tap=(open,armed)=>{ c.armed=armed; press({point:"0",open}); };
  c.root.querySelector=()=>null;
  c.pick=()=>{};
  tap("2026-04-01",false);
  assert.equal(c.tab,3,"a first touch only shows the detail");
  tap("2026-04-01",true);
  assert.deepEqual([c.tab,c.past],[2,"2026-04-01"]);
  tap("2026-04-12",true);
  assert.deepEqual([c.tab,c.past],[0,"2026-04-12"]);
  press({period:"2"});
  assert.deepEqual([c.tab,c.past],[2,"2026-04-01"]);
  press({period:"2"});
  assert.deepEqual([c.tab,c.past],[2,null],"a second press returns to the current month");
  tap("2026-06-14",true);
  assert.deepEqual([c.tab,c.past],[0,null]);
});

test("past periods hide the empty droplet gauge and show daily average except for a single day",async()=>{
  const rows=daysFrom("2026-01-01",165,[100,0.5]);
  for (const tab of [1,2]) {
    const {c,press,settled}=browsing(tab,rows,"fr");
    await settled();
    press({step:"-1"});
    await settled();
    assert.doesNotMatch(c.root.innerHTML,/class="gauge"/);
    assert.match(c.root.innerHTML,/Moyenne · 100\sL\/j/);
  }
  const {c,press,settled}=browsing(2,rows,"fr");
  c.setConfig({...c.cfg,period:"month",privacy:true});
  press({step:"-1"});
  await settled();
  assert.doesNotMatch(c.root.innerHTML,/€|class="gauge"/);
  assert.match(c.root.innerHTML,/Moyenne · 100\sL\/j/);

  const single=browsing(0,rows,"fr");
  await single.settled();
  single.press({step:"-1"});
  await single.settled();
  assert.doesNotMatch(single.c.root.innerHTML,/class="gauge"|Moyenne · \d+\sL\/j/);
});

test("monthly chart marks weekends and leaves weekdays unmarked",async()=>{
  const {c,settled}=browsing(2,daysFrom("2026-06-01",14,[100,0.5]),"fr");
  const box={querySelector:()=>({addEventListener(){}})};
  await settled();
  c.root.querySelector=selector=>selector===".graph"?box:null;
  c.chosen="m³";
  c.renderChart();
  assert.match(box.innerHTML,/class="col[^"]*weekend" data-point="5"/);
  assert.match(box.innerHTML,/class="col[^"]*weekend" data-point="6"/);
  assert.doesNotMatch(box.innerHTML,/class="col[^"]*weekend" data-point="0"/);
});

test("refresh button gets busy class while syncing",()=>{
  const c=refreshCard();
  assert.match(c.root.innerHTML,/class="round refresh"/);
  c.busy=true;
  c.render();
  assert.match(c.root.innerHTML,/class="round refresh busy"/);
});

test("editor shows readable device names while keeping subscription ids as values",()=>{
  const h={...home(),language:"fr",devices:{a:{name:"Compteur A",name_by_user:"Maison"},b:{name:"Jardin"}}};
  addMeter(h,"a","100","12");
  addMeter(h,"b","200","34");
  const editor=new Editor();
  editor.append=()=>{};
  editor.setConfig({});
  editor.hass=h;
  const options=()=>editor.form.schema.find(f=>f.name==="meter").selector.select.options;
  assert.deepEqual(Array.from(options(),o=>[o.value,o.label]),[
    ["auto","Automatique"],
    ["100","Maison (100)"],
    ["200","Jardin (200)"],
  ]);
  editor.hass={...h,devices:{...h.devices,b:{name:"Arrosage 200"}}};
  assert.equal(options()[2].label,"Arrosage 200");
});
