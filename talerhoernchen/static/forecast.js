import { $, btn, d, euro, h, long, monthName, select, short, sum } from './core.js'

export function scenarios(point, points) {
  const values = [
    ['frugal', 'Sparsam'],
    ['balance', 'Realistisch'],
    ['highSpending', 'Hohe Ausgaben'],
  ]
  const risk = points?.find((p) => p.highSpending < 0)
  return h`<div class="forecastScenarios" aria-label="Szenarien am ${long(point.date)}">
    ${values.map(([key, name]) => h`<div class="${key}">
      <small>${name}</small><b class="${point[key] < 0 ? 'negative' : ''}">${euro(point[key])}</b>
    </div>`)}
    ${risk && !points.some((p) => p.balance < 0) && d.balance >= 0 &&
      h`<small class="scenarioRisk">Bei hohen Ausgaben könnte das Konto am ${short(risk.date)} ins Minus rutschen.</small>`}
  </div>`
}

function profileLine(profile, model) {
  const { category, daily, rates, method, interval, amount } = profile
  const name = method === 'fuel' ? 'Tanken' : category || 'Ohne Kategorie'
  const detail = method === 'fuel'
    ? euro(amount) + ' etwa alle ' + interval.toLocaleString('de-DE') + ' Tage'
    : method === 'long' ? 'Ø über ' + Math.max(7, model.days) + ' Tage'
      : rates.map((rate, i) => h`<span>${Math.max(7, Math.min(model.days, model.windows[i]))} Tage · ${euro(rate)} × ${model.weights[i]} %</span>`)
  return h`<div class="modelLine"><span class="grow">${name}<small>${detail}</small></span><b>${euro(daily)}/Tag</b></div>`
}

function breakdown(month) {
  const model = d.forecast.model
  const { total, groups } = model.estimates[month]
  return h`<div class="spread wrap"><b>Schätzung für den vollen Monat</b><b>${euro(total)}</b></div>
    ${groups.map((group) => h`<details class="modelGroup">
      <summary><b>${group.key}</b> · ${euro(group.expected)}</summary>
      ${group.indices.map((i) => profileLine(model.profiles[i], model))}
      ${group.scheduled > 0 && h`<small>${euro(group.scheduled)} regelmäßige Zahlungen sind separat berücksichtigt.</small>`}
      <div class="modelLine"><span>Hochrechnung<small>${group.purchaseDays} Einkaufstage</small></span><b>${euro(group.observed)} × ${group.weight} %</b></div>
      ${group.weight < 100
        ? h`<div class="modelLine"><span>Plan ohne Serien</span><b>${euro(group.planned)} × ${100 - group.weight} %</b></div>`
        : h`<small>Kein gespeichertes Limit für diese Kategorie.</small>`}
      <div class="modelLine"><b>Gewichtete Summe</b><b>${euro(group.expected)}</b></div>
    </details>`)}
    ${!groups.length && h`<small>Für diesen Monat fehlen variable Ausgaben und gespeicherte Limits.</small>`}`
}

export function bindBreakdown() {
  const picker = $('#forecastModel select')
  const update = () => { $('#forecastGroups').innerHTML = breakdown(picker.value) }
  picker.onchange = update
  update()
}

const reasons = { manual: 'Sonderausgabe', outlier: 'Ungewöhnlich hoher Betrag', rare: 'Seltene Anschaffung' }

function accuracyPanel() {
  const { results, fresh } = d.forecast.accuracy
  return h`<details id="forecastAccuracy">
    <summary>Wie genau war die Prognose?</summary>
    <p>Wir vergleichen die realistische Prognose mit dem erfassten Kontostand am Zieltag. Angezeigt wird der mittlere absolute Fehler für dieselben Haushaltskonten.</p>
    ${results.map(({ days, count, last, error }) => h`<div class="accuracyRow">
      <div class="spread wrap"><b>${days} Tage</b><b>${count ? euro(error) + ' Abweichung' : 'Noch kein Vergleich'}</b></div>
      ${last && h`<small>${count} ${count === 1 ? 'Vergleich' : 'Vergleiche'} · Zuletzt vom ${long(last.start)} zum ${long(last.date)}
        <br>Prognose ${euro(last.predicted)} · Erfasst ${euro(last.actual)}</small>`}
    </div>`)}
    <small>${fresh ? 'Die heutige Prognose ist vorgemerkt.' : 'Für eine neue Messung brauchen alle Haushaltskonten einen Saldo von heute.'}
    Wir speichern pro Tag die letzte Prognose mit aktuellen Salden. Tage ohne passenden Saldo bleiben offen.</small>
  </details>`
}

export function forecastDetails(points) {
  const { pace, model } = d.forecast
  const months = [...new Set(points.map((p) => p.date.slice(0, 7)))]
  const { excluded, days, deviation } = model
  return h`<article id="forecastModel">
    <div class="spread wrap"><h2>Variable Ausgaben</h2><b>${euro(-sum(points, (p) => p.variable))} bis ${short(points.at(-1).date)}</b></div>
    <p>Bis Monatsende rechnen wir mit ${euro(pace)} pro Tag. Bestätigte Zahlungstermine und externe Sparraten zählen in allen Szenarien gleich.</p>
    <details>
      <summary>Berechnung nach Kategorien</summary>
      <p>${days ? 'Die Historie umfasst ' + days + (days === 1 ? ' abgeschlossenen Tag.' : ' abgeschlossene Tage.') : 'Bislang gibt es keine abgeschlossenen Tage mit Buchungen.'}
      Die letzten 90, 30 und 7 Tage zählen mit 50, 30 und 20 %. Auch Tage ohne Ausgaben zählen mit.
      ${days < 90 && 'Bei kürzerer Historie nehmen wir die verfügbaren Tage, mindestens aber sieben als Teiler.'}
      Seltene Käufe und Drogerieartikel verteilen wir über den längeren Zeitraum.
      Beim Tanken berücksichtigen wir typische Beträge und Abstände.</p>
      <p>Bei 90 Tagen Historie und mindestens drei Einkaufstagen je Limit zählen die Ausgaben zu 70 % und der Monatsplan zu 30 %.
      Mit weniger Daten zählt der Plan stärker. Ohne Limit zählt nur die Historie. Tageswerte sind gerundet.</p>
      ${select('modelMonth', 'Monat', months.map((month) => [month, monthName(month)]), months[0])}
      <div id="forecastGroups"></div>
    </details>
    ${excluded.length > 0 && h`<details>
      <summary>Aus der Schätzung ausgenommen (${excluded.length})</summary>
      <p>Diese Beträge zählen weiterhin im Kontostand und im Budget. Tippe auf eine Buchung, um sie zu bearbeiten.</p>
      ${excluded.map((r) => btn('bookingEdit', h`<span class="grow"><b>${r.name}</b>
        <small>${short(r.date)} · ${r.category || 'Ohne Kategorie'} · ${reasons[r.reason]}${r.limit && ' über ' + euro(r.limit)}</small></span>
        <b>${euro(r.amount)}</b>`, 'row', r.id))}
    </details>`}
    <details>
      <summary>Wie entstehen die drei Szenarien?</summary>
      <p>Die Linie zeigt den realistischen Kontostand. Die grüne Fläche steht für geringere, die orange für höhere Ausgaben.
      ${deviation == null
        ? 'Bis genügend Wochen mit Buchungen vorliegen, variieren wir die geschätzten Ausgaben um 20 %.'
        : 'Die Streuung der wöchentlichen Ausgaben beträgt ' + euro(deviation) + ' über ' + model.weeks + ' volle Wochen. Für den gewählten Zeitraum multiplizieren wir sie mit der Quadratwurzel der Anzahl Wochen.'}
      Der Abstand bleibt auf die geschätzten variablen Ausgaben begrenzt. Die Szenarien zeigen mögliche Verläufe. Sie geben keine Eintrittswahrscheinlichkeit an.</p>
    </details>
    ${accuracyPanel()}
  </article>`
}
