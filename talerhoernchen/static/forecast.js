import { $, actions, btn, d, dialog, euro, h, icon, long, monthMove, monthName, select, short, show, sum } from './core.js'

export function scenarios(point, points, opening = d.balance) {
  const planned = points ? points.some((p) => p.planned) : point.planned
  const values = [
    ...(planned ? [['balance', 'Nach Budget']] : []),
    [planned ? 'estimateBalance' : 'balance', 'Schätzung'],
    ['frugal', 'Sparsam'],
    ['highSpending', 'Hohe Ausgaben'],
  ]
  const shortfall = points?.find((p) => p.estimateBalance < 0 && p.balance >= 0)
  const risk = points?.find((p) => p.highSpending < 0)
  return h`<div class="forecastScenarios" aria-label="Szenarien am ${long(point.date)}">
    ${values.map(([key, name]) => h`<div class="${key}">
      <small>${name}</small><b class="${point[key] < 0 ? 'negative' : ''}">${euro(point[key])}</b>
    </div>`)}
    ${shortfall && h`<small class="scenarioRisk">Am ${short(shortfall.date)} droht ein Minus. Die Schätzung ergibt ${euro(shortfall.estimateBalance)}, der Budgetplan ${euro(shortfall.balance)}.</small>`}
    ${!shortfall && risk && !points.some((p) => p.balance < 0) && opening >= 0 &&
      h`<small class="scenarioRisk">Bei hohen Ausgaben könnte das Konto am ${short(risk.date)} ins Minus rutschen.</small>`}
  </div>`
}

const methodNames = {
  recent: 'Bisherige Kurzfristprognose',
  week: 'Letzte 7 Tage',
  quarter: '3 Monate',
  half: '6 Monate',
  year: '12 Monate',
  twoYears: '24 Monate',
  history: 'Bis zu 36 Monate',
  trend: 'Aktueller Trend',
  season: 'Gleicher Monat der Vorjahre',
  mix: 'Gewichteter Monatsvergleich',
}
const weekdays = ['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag', 'Sonntag']

function timing(profile) {
  if (profile.shape === 'weekday') return 'Höchste Ausgaben am ' + weekdays[profile.weekday]
  if (profile.shape === 'payday') return 'Am Gehaltstag und den beiden Folgetagen etwa ' +
      profile.factor.toLocaleString('de-DE') + '-mal so viel wie an anderen Tagen'
  if (profile.shape === 'interval') return 'Tankrhythmus etwa alle ' + profile.gap + ' Tage'
  return 'Gleichmäßig über den Monat verteilt'
}

function profileLine(profile, model, detail) {
  const { category, rates, method, interval, amount, scores, change } = profile
  const { daily, weights, methods, years, progress, special, ordinary } = detail
  const name = method === 'fuel' ? 'Tanken' : category || 'Ohne Kategorie'
  const short = method === 'fuel'
    ? euro(amount) + ' etwa alle ' + interval.toLocaleString('de-DE') + ' Tage'
    : method === 'long' ? 'Ø über ' + Math.max(7, model.recentDays) + ' Tage'
      : rates.map((rate, i) => h`<span>${model.divisors[i]} Tage · ${euro(rate)} × ${model.weights[i]} %</span>`)
  const keys = Object.keys(methods).sort((a, b) => (weights[b] || 0) - (weights[a] || 0))
  const calibrated = profile.calibrated || profile.annual
  return h`<div class="modelLine"><span class="grow"><b>${name}</b>
      <small>${timing(profile)}</small>
      ${profile.plans.map((p) => p.kind === 'regular'
        ? h`<small>Größerer Kauf · ${euro(p.amount)} ${p.every === 1 ? 'monatlich' : 'alle ' + p.every + ' Monate'} um den ${p.day}.</small>`
        : h`<small>Unregelmäßige Anschaffungen · ${euro(p.amount)} im Monatsmittel</small>`)}
      ${profile.plans.length > 0 && h`<small>Für diesen Monat zusätzlich angesetzt · ${euro(special)}</small>`}
      ${progress && h`<small>Bis gestern · ${euro(progress.actual)} laufend ausgegeben, ${euro(progress.expected)} erwartet</small>`}
      ${change != null && h`<small>Letzte 90 Tage gegenüber den 90 davor · ${change > 0 ? '+' : ''}${change.toLocaleString('de-DE')} %</small>`}
      ${years.length > 0 && h`<small>Vorjahresmonate · laufende Käufe
        ${years.map((year) => {
          const month = year + '-' + detail.month
          return h`<span>${monthName(month)} · ${euro(profile.previousMonths[month])}</span>`
        })}</small>`}
    </span><b>${euro(daily)}/Tag</b></div>
    <details class="methodScores"><summary>${calibrated ? 'Methoden und Gewichte' : 'Kurzfristprognose'} · ${name}</summary>
      ${calibrated && h`<small>Die erste Zahl zeigt die Hochrechnung für den ganzen Monat. Kleine Fehler bei früheren Tests erhöhen das Gewicht. Bei wenigen Tests bleibt der Einfluss begrenzt.</small>
        ${keys.map((key) => h`<div class="modelLine"><span class="grow">${methodNames[key]}
          <small>${scores[key] ? euro(scores[key].error) + ' mittlere Abweichung · ' + scores[key].count + ' Tests' : 'Noch kein Vergleich'}</small>
          </span><b>${euro(methods[key])} × ${weights[key] || 0} %</b></div>`)}
        ${methods.mix != null && h`<small>Der Monatsvergleich kombiniert 24, 12, 6 und 3 Monate sowie den Vorjahresmonat mit 25, 25, 20, 15 und 15 %. Fehlt ein Zeitraum, verteilen wir dessen Gewicht anteilig.</small>`}`}
      <small>Nach Gewichtung für den Haushalt · ${euro(ordinary)} laufende Ausgaben</small>
      <small>Kurzfristige Berechnung</small><small>${short}</small>
    </details>`
}

function learningStatus(model) {
  const { comparisons, profiles, complete, gaps } = model
  const learned = profiles.filter((p) => p.calibrated).length
  const hasPlan = Object.values(model.estimates)[0].groups.some((g) => g.planned > 0)
  const title = learned ? 'Selbstkalibriert' : profiles.length ? 'Lernphase' : hasPlan ? 'Monatsplan' : 'Erste Schritte'
  const description = learned
    ? 'Die Prognose passt die Gewichte je Kategorie anhand früherer Fehler an. Neue Kategorien beginnen mit der Kurzfristprognose.'
    : profiles.length ? 'Die ersten Buchungen fließen bereits ein. Nach drei prüfbaren Monaten pro Kategorie passt die App die Gewichte automatisch an.'
      : hasPlan ? 'Für die ersten Tage verwenden wir die gespeicherten Monatslimits. Sobald Ausgaben vorliegen, zählen die Buchungen mit.'
        : 'Die Kurve enthält noch keine Schätzung für den Alltag. Trage Monatslimits ein oder erfasse Ausgaben. Auch ein Import älterer Buchungen zählt sofort.'
  return h`<div class="learningStatus">
    <div class="spread wrap"><b>${title}</b><small>${complete} ${complete === 1 ? 'voller Monat' : 'volle Monate'} · ${comparisons.length} Monatstests</small></div>
    <p>${description}</p>
    ${!profiles.length && !hasPlan && btn('go', 'Budget planen', 'textbtn', 'budget')}
    ${gaps.length > 0 && h`<small>Monate ohne Haushaltsbuchungen übersprungen · ${gaps.map(monthName).join(', ')}</small>`}
  </div>`
}

function difference(value) {
  if (!value) return 'Genau getroffen'
  return euro(Math.abs(value)) + (value > 0 ? ' zu hoch' : ' zu niedrig')
}

function household(model) {
  const { weight, bias, windows } = model.calibration
  if (!windows.some((w) => w.used) && !bias) return ''
  return h`<details class="householdMethods">
    <summary>Gewichtung für den Haushalt</summary>
    <p>Für den gesamten Haushalt zählen die Kategorieprognosen zu <b>${weight} %</b> und die Kurzfristprognose zu <b>${100 - weight} %</b>. Je kleiner der mittlere absolute Fehler, desto stärker zählt die Methode. Bei wenigen unterschiedlichen Ergebnissen hat die Kurzfristprognose Vorrang.</p>
    <div class="methodWindows">
      ${windows.filter((w) => w.used).map((w) => h`<div>
          <b>Letzte ${w.months} Monate</b>
          <span>Kategorien ${euro(w.category)}</span><span>Kurzfristig ${euro(w.baseline)}</span>
        </div>`)}
    </div>
    <p>${bias ? 'Beide Methoden lagen wiederholt ' + (bias < 0 ? 'zu hoch' : 'zu niedrig') +
      '. Für laufende Ausgaben korrigieren wir die Schätzung um ' + (bias > 0 ? '+' : '') + bias + ' %.'
      : 'Für eine zusätzliche Korrektur der laufenden Ausgaben gibt es aktuell kein ausreichend stabiles Muster.'}</p>
  </details>`
}

function comparisonValues(model, month) {
  const prior = (months) => model.monthlyActuals[monthMove(month, -months)]
  const recent = [prior(1), prior(2), prior(3)]
  return {
    previous: prior(12),
    median: recent.every(Number.isFinite) ? recent.sort((a, b) => a - b)[1] : null,
  }
}

function referenceTests(model) {
  const rows = model.comparisons.map((r) => ({ ...r, ...comparisonValues(model, r.month) }))
    .filter((r) => r.previous != null && r.median != null)
  if (!rows.length) return ''
  return h`<details class="referenceTests">
    <summary>Vergleich mit Median und Vorjahr</summary>
    <p>Mittlerer absoluter Fehler für dieselben ${rows.length} ${rows.length === 1 ? 'Monat' : 'Monate'} mit vollständigen Vergleichswerten. Der Median ist der mittlere Betrag der drei vorangegangenen Kalendermonate.</p>
    ${[['predicted', 'Schätzung'], ['baseline', 'Kurzfristprognose'], ['median', 'Median der letzten 3 Monate'],
       ['previous', 'Gleicher Monat im Vorjahr']].map(([key, name]) =>
       h`<div class="modelLine"><span>${name}</span><b>${euro(Math.round(sum(rows, (r) => Math.abs(r[key] - r.actual)) / rows.length))}</b></div>`)}
    <small>Der heutige Budgetplan wird nicht rückwirkend angewendet.</small>
  </details>`
}

function monthTest(r) {
  const { previous, median } = comparisonValues(d.forecast.model, r.month)
  return h`<details class="accuracyRow">
    <summary><span>${monthName(r.month)}</span><span>${difference(r.predicted - r.actual)}</span></summary>
    <div class="monthTest">
      <b>Prognose ${euro(r.predicted)} · Gebucht ${euro(r.actual)}</b>
      ${previous != null && h`<small>${monthName(monthMove(r.month, -12))} · ${euro(previous)} · ${difference(previous - r.actual)}</small>`}
      ${median != null && h`<small>Median der letzten drei Monate · ${euro(median)} · ${difference(median - r.actual)}</small>`}
      <small>Kategorien ${euro(r.categoryTotal)} × ${r.weight} % · Kurzfristig ${euro(r.baseline)} × ${100 - r.weight} %</small>
      ${r.bias !== 0 && h`<small>Korrektur für laufende Ausgaben ${r.bias > 0 ? '+' : ''}${r.bias} %</small>`}
      <p>Größte Abweichungen zuerst. „Zu hoch“ bedeutet, dass weniger ausgegeben wurde als geschätzt.</p>
      ${r.categories.map((c) => h`<div class="categoryError">
        <div class="spread wrap"><b>${c.category || 'Ohne Kategorie'}</b>
          <b class="${c.difference < 0 ? 'negative' : ''}">${difference(c.difference)}</b></div>
        <small>Prognose ${euro(c.predicted)} · Gebucht ${euro(c.actual)}</small>
        ${c.special > 0 && h`<small>Davon für größere Käufe erwartet ${euro(c.special)}</small>`}
      </div>`)}
    </div>
  </details>`
}

function replayPanel(model) {
  const tests = model.comparisons
  if (!tests.length) return ''
  const error = (key) => Math.round(sum(tests, (r) => Math.abs(r.actual - r[key])) / tests.length)
  return h`<details id="forecastReplay">
    <summary>Rücktest der Alltagsausgaben</summary>
    <p>Für jeden Testmonat verwenden wir nur frühere Buchungen und die heutigen Zuordnungen. Wir prüfen die Ausgaben zum Monatsanfang vor dem Abgleich mit Budget und laufendem Monat. Markierte Sonderausgaben bleiben außen vor.</p>
    <div class="replayGrid">
      <div><small>Gesamtprognose</small><b>${euro(error('predicted'))}</b></div>
      <div><small>Nur Kategorieprognosen</small><b>${euro(error('categoryTotal'))}</b></div>
      <div><small>Kurzfristprognose</small><b>${euro(error('baseline'))}</b></div>
    </div>
    <small>Mittlere absolute Abweichung pro Monat. Jeder Monat zählt einmal. Öffne einen Monat für die Aufschlüsselung nach Kategorien.</small>
    ${referenceTests(model)}
    <div class="replayRows">${tests.slice().reverse().map(monthTest)}</div>
  </details>`
}

function bandExplanation(model) {
  const usable = Object.entries(model.bands).filter(([, value]) => value.count >= 4)
  if (usable.length) return h`<p>Die Tage geben an, wie weit die Prognose jeweils vorausblickte. Ab vier Vergleichen wählen wir den Betrag, den mindestens 80 % der absoluten Fehler nicht überschritten haben. Vergleiche echter Kontostände haben Vorrang.</p>
    ${usable.map(([days, value]) => h`<div class="modelLine"><span class="grow">${days} Tage · ${value.measured ? 'Kontostand' : 'Rücktest der Alltagsausgaben'}
        <small>${value.count} Vergleiche · Ø ${euro(value.error)} Abweichung</small>
        <small>${value.measured ? 'Saldo niedriger als geschätzt' : 'Mehr ausgegeben als geschätzt'} in ${value.shortfalls} von ${value.count} Fällen${value.shortfalls > 0 && ' · höchstens ' + euro(value.largestShortfall) + ' Unterschied'}</small>
      </span><b>± ${euro(value.width)}</b></div>`)}
    <p>Zwischen den Messpunkten und darüber hinaus schätzen wir den Verlauf über die Quadratwurzel der Dauer. Der Abstand kann beim Wechsel zu einem längeren Zeitraum gleich bleiben.</p>`
  return h`<p>${model.deviation == null
    ? 'Bis genügend Wochen mit Buchungen vorliegen, variieren wir die geschätzten Ausgaben um 20 %.'
    : 'Die Streuung der wöchentlichen Ausgaben beträgt ' + euro(model.deviation) + ' über ' + model.weeks + ' volle Wochen. Für den gewählten Zeitraum multiplizieren wir sie mit der Quadratwurzel der Anzahl Wochen.'}</p>`
}

function monthlyCalculation(model, group, details) {
  const { weight, bias } = model.calibration
  return h`${group.indices.length > 0 && h`<small>Für die Hochrechnung zählen die Kategorieprognosen zu ${weight} % und die Kurzfristprognose zu ${100 - weight} %.${bias !== 0 && ' Korrektur für laufende Ausgaben um ' + bias + ' %.'}</small>`}
      ${group.scheduled > 0 && h`<small>${euro(group.scheduled)} regelmäßige Zahlungen sind separat berücksichtigt.</small>`}
      <div class="modelLine"><span>Hochrechnung<small>${group.purchaseDays} ${group.purchaseDays === 1 ? 'Einkaufstag' : 'Einkaufstage'} in ${group.days} ${group.days === 1 ? 'Tag' : 'Tagen'}</small></span><b>${euro(group.observed)} × ${group.weight} %</b></div>
      ${group.weight < 100
        ? h`<div class="modelLine"><span>Plan ohne Serien</span><b>${euro(group.planned)} × ${100 - group.weight} %</b></div>`
        : h`<small>Kein gespeichertes Limit für diese Kategorie.</small>`}
      ${group.adjustment !== 0 && h`<div class="modelLine"><span>Anpassung für den Restmonat</span><b>${group.adjustment > 0 ? '+' : ''}${euro(group.adjustment)}</b></div>`}
      <div class="modelLine"><b>Schätzung für den Monat</b><b>${euro(group.expected)}</b></div>
      ${group.indices.map((i) => profileLine(model.profiles[i], model, details[i]))}`
}

function breakdown(month) {
  const model = d.forecast.model
  const { total, groups, details } = model.estimates[month]
  return h`<div class="spread wrap"><b>Schätzung für den vollen Monat</b><b>${euro(total)}</b></div>
    ${groups.map((group) => h`<details class="modelGroup">
      <summary><b>${group.key}</b> · ${euro(group.expected)}</summary>
      ${monthlyCalculation(model, group, details)}
    </details>`)}
    ${!groups.length && h`<small>Für diesen Monat fehlen variable Ausgaben und gespeicherte Limits.</small>`}`
}

// Read the actual cents used on each date, including partial pay periods,
// partial calendar months, dated purchases and rounding remainders.
function periodGroups(points, model, plans) {
  const rows = new Map()
  function row(key) {
    if (!rows.has(key)) rows.set(key, { key, plan: 0, estimate: 0, limits: new Map(), months: new Map() })
    return rows.get(key)
  }
  for (const point of points) {
    const month = point.date.slice(0, 7)
    const i = Number(point.date.slice(-2)) - 1
    for (const group of model.estimates[month].groups) {
      const item = row(group.key)
      const part = item.months.get(month) || { group, amount: 0, large: 0, adjustment: 0, days: 0 }
      part.amount += group.daily[i]
      part.large += group.largeDaily?.[i] || 0
      part.adjustment += group.adjustmentDaily?.[i] || 0
      part.days++
      item.months.set(month, part)
      item.estimate += group.daily[i]
      if (!point.planned) item.plan += group.daily[i]
    }
  }
  for (const plan of plans) {
    const start = Date.parse(plan.start)
    const from = Math.max(0, (Date.parse(points[0].date) - start) / 86400000)
    const until = (Date.parse(points.at(-1).date) - start) / 86400000 + 1
    for (const group of plan.groups) {
      const amount = sum(group.daily.slice(from, until))
      const item = row(group.key)
      item.plan += amount
      item.limits.set(plan, { group, amount })
    }
  }
  return [...rows.values()].sort((a, b) => b.estimate - a.estimate || b.plan - a.plan)
}

const dates = (first, last) => first === last ? long(first) : long(first) + ' – ' + long(last)
const line = (name, value) => h`<div class="modelLine"><span>${name}</span><b>${euro(value)}</b></div>`

function groupExplanation(item, model) {
  const profiles = [...new Set([...item.months.values()].flatMap((p) => p.group.indices))]
    .map((i) => model.profiles[i])
  return h`${[...item.limits].map(([plan, { group, amount }]) => {
    const left = group.limit - group.spent - group.pending
    return h`<div class="budgetMath">
      <b>Budget bis ${long(plan.end)}</b>
      ${line('Kategorienlimit', group.limit)}
      ${group.spent !== 0 && line('Schon ausgegeben', -group.spent)}
      ${group.pending > 0 && line('Offene Zahlungen', -group.pending)}
      ${group.amount !== left && line(left < 0 ? 'Bereits über dem Limit' : 'Ausgleich für überzogene Kategorien', group.amount - left)}
      ${line('Für weitere Einkäufe eingeplant', group.amount)}
      ${amount !== group.amount && line('Davon im gewählten Zeitraum', amount)}
    </div>`
  })}
  ${[...item.months].map(([month, part]) => h`<div class="estimateMath">
    ${line('Schätzung für ' + part.days + (part.days === 1 ? ' Tag' : ' Tage') + ' im ' + monthName(month), part.amount)}
    ${(part.large !== 0 || part.adjustment !== 0) && line('Laufende Ausgaben', part.amount - part.large - part.adjustment)}
    ${part.large !== 0 && line('Größere Käufe', part.large)}
    ${part.adjustment !== 0 && line('Anpassung im laufenden Monat', part.adjustment)}
    <details><summary>So entsteht die Monatsschätzung</summary>
      ${monthlyCalculation(model, part.group, model.estimates[month].details)}
    </details>
  </div>`)}
  ${profiles.length > 0 && h`<details class="recentSpending">
    <summary>Laufende Käufe der letzten 90 Tage</summary>
    <small>Erfasste Tage bis gestern. Separat geschätzte größere Käufe und ausgenommene Käufe fehlen hier.</small>
    ${Object.entries(model.recentMonths).reverse().map(([month, days]) => {
      const amount = sum(profiles, (p) => p.recentTotals[month] || 0)
      return h`<div class="modelLine"><span>${monthName(month)} · ${days} ${days === 1 ? 'Tag' : 'Tage'}</span>
        <b>${euro(amount)} · Ø ${euro(Math.round(amount / days))} pro Tag</b></div>`
    })}
  </details>`}`
}

actions.variableDetails = (range) => {
  const [first, last = first] = range.split('/')
  const { model, budgetPlans } = d.forecast
  const points = d.forecast.points.filter((p) => p.date >= first && p.date <= last)
  const plans = budgetPlans.filter((p) => p.start <= last && p.end >= first)
  const items = periodGroups(points, model, plans)
  const planned = -sum(points, (p) => p.variable)
  const estimated = -sum(points, (p) => p.estimateVariable)
  const end = points.at(-1)
  const delta = estimated - planned
  show('Variable Ausgaben', h`<div class="variableDetails stack">
    <div class="costSummary">
      <b>${dates(first, last)}</b>
      ${plans.length > 0 && h`<div class="spread wrap">Nach Budget<strong>${euro(planned)}</strong></div>`}
      <div class="spread wrap">Schätzung<strong>${euro(estimated)}</strong></div>
      ${plans.length > 0 && h`<small class="${delta > 0 ? 'negative' : ''}">${delta === 0 ? 'Beide Beträge stimmen überein.' :
        'Bei gleichbleibendem Verhalten wären das ' + euro(Math.abs(delta)) + (delta > 0 ? ' mehr' : ' weniger') + ' als geplant.'}</small>`}
    </div>
    <p>${plans.length ? 'Die Hauptlinie verteilt den Rest nach offenen Zahlungen auf die verbleibenden Tage.' :
      'Für diesen Zeitraum fehlt ein Budget mit festem Ende. Die Hauptlinie folgt der Schätzung.'}
      Die Schätzung kombiniert frühere Einkäufe mit vorhandenen Monatslimits. Zahlungen unter „Aus Monatslimits“ zählen separat.</p>
    <div class="variableList">
      <div class="variableColumns"><span>Kategorie</span><span>${plans.length ? 'Budget' : ''}</span><span>Schätzung</span></div>
      ${items.map((item) => h`<details class="variableGroup"><summary class="variableColumns">
        <span>${icon('chevron-right', 15)}${item.key}</span><b>${plans.length ? euro(item.plan) : ''}</b>
        <b class="${item.estimate > item.plan ? 'negative' : ''}">${euro(item.estimate)}</b>
      </summary><div></div></details>`)}
      ${!items.length && h`<small>Für diesen Zeitraum liegen keine Schätzwerte vor.</small>`}
    </div>
    <small>Öffne eine Kategorie für die Rechnung. Bei hohen Ausgaben läge der Kontostand am ${long(last)} bei ${euro(end.highSpending)}. Der tatsächliche Stand kann niedriger sein.</small>
  </div>`, true)
  dialog.querySelectorAll('.variableGroup').forEach((el, i) => {
    el.ontoggle = () => {
      if (el.open && !el.lastElementChild.hasChildNodes()) el.lastElementChild.innerHTML = groupExplanation(items[i], model)
    }
  })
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
    <p>Wir vergleichen beide Linien mit dem erfassten Kontostand am Zieltag. Angezeigt wird die durchschnittliche absolute Abweichung für dieselben Haushaltskonten. Die Budgetlinie wird ab dem ersten verfügbaren Plan separat gemessen.</p>
    ${results.map(({ days, count, last, error, planCount, planError }) => h`<div class="accuracyRow">
      <div class="spread wrap"><b>${days} Tage · Schätzung</b><b>${count ? euro(error) + ' Abweichung' : 'Noch kein Vergleich'}</b></div>
      ${last && h`<small>${count} ${count === 1 ? 'Vergleich' : 'Vergleiche'} · Zuletzt vom ${long(last.start)} zum ${long(last.date)}
        <br>Prognose ${euro(last.predicted)} · Erfasst ${euro(last.actual)}</small>`}
      <div class="spread wrap"><b>Budgetplan</b><b>${planCount ? euro(planError) + ' Abweichung' : 'Noch kein Vergleich'}</b></div>
      <small>Messungen · Schätzung ${count} · Budgetplan ${planCount}</small>
    </div>`)}
    <small>${fresh ? 'Die heutige Prognose ist vorgemerkt.' : 'Für eine neue Messung brauchen alle Haushaltskonten einen Saldo von heute.'}
    Wir speichern pro Tag die letzte Prognose mit aktuellen Salden. Tage ohne passenden Saldo bleiben offen.</small>
  </details>`
}

export function forecastDetails(points) {
  const { model } = d.forecast
  const months = [...new Set(points.map((p) => p.date.slice(0, 7)))]
  const { excluded, days } = model
  return h`<article id="forecastModel">
    <div class="spread wrap"><h2>Variable Ausgaben</h2>
      ${btn('variableDetails', h`Bis ${short(points.at(-1).date)} aufschlüsseln ${icon('chevron-right', 16)}`, 'textbtn', points[0].date + '/' + points.at(-1).date)}
    </div>
    <p>${points.some((p) => p.planned) && h`Die durchgezogene Linie folgt deinem Budget. Bis ${long(points.at(-1).date)} sind ${euro(-sum(points, (p) => p.variable))} für weitere Einkäufe eingeplant. `}
      Die Schätzung für diesen Zeitraum beträgt ${euro(-sum(points, (p) => p.estimateVariable))}, davon ${euro(-points[0].estimateVariable)} für ${points[0].date === d.today ? 'heute' : 'den ' + long(points[0].date)}.</p>
    ${learningStatus(model)}
    ${household(model)}
    <details>
      <summary>Berechnung nach Kategorien</summary>
      <p>${days ? 'Die Historie umfasst ' + days + (days === 1 ? ' abgeschlossenen Tag.' : ' abgeschlossene Tage.') : 'Bislang gibt es keine abgeschlossenen Tage mit Buchungen.'}
      Wir berücksichtigen bis zu 36 Monate. Am Anfang zählen die letzten 90, 30 und 7 Tage mit 50, 30 und 20 %. Auch Tage ohne Ausgaben zählen mit.
      ${days < 90 && 'Bei kürzerer Historie nehmen wir die verfügbaren Tage, mindestens aber sieben als Teiler.'}
      Seltene Käufe und Drogerieartikel verteilen wir über den längeren Zeitraum.
      Beim Tanken berücksichtigen wir typische Beträge und Abstände.</p>
      <p>Je Limit zählen wir die Tage ab dem ersten berücksichtigten Kauf. Ab 90 erfassten Tagen und mindestens drei Einkaufstagen zählen die Ausgaben zu 70 % und der Monatsplan zu 30 %.
      Mit weniger Daten zählt der Plan stärker. Ohne Limit zählt nur die Historie. Tageswerte sind gerundete Monatsdurchschnitte. Typische Wochentage, Tankabstände und die ersten drei Tage ab Gehalt können die Verteilung verändern.</p>
      <p>Ab sieben abgeschlossenen Tagen vergleichen wir laufende Käufe mit dem erwarteten Tagesverlauf. Bei ausreichenden Daten passen wir die verbleibenden laufenden Ausgaben um höchstens 15 % an. Bestätigte Termine und separat geschätzte größere Käufe bleiben unverändert.</p>
      ${select('modelMonth', 'Monat', months.map((month) => [month, monthName(month)]), months[0])}
      <div id="forecastGroups"></div>
    </details>
    ${replayPanel(model)}
    ${excluded.length > 0 && h`<details>
      <summary>Aus der Schätzung ausgenommen (${excluded.length})</summary>
      <p>Diese Beträge zählen weiterhin im Kontostand und im Budget. Tippe auf eine Buchung, um sie zu bearbeiten.</p>
      ${excluded.map((r) => btn('bookingEdit', h`<span class="grow"><b>${r.name}</b>
        <small>${short(r.date)} · ${r.category || 'Ohne Kategorie'} · ${reasons[r.reason]}${r.limit && ' über ' + euro(r.limit)}</small></span>
        <b>${euro(r.amount)}</b>`, 'row', r.id))}
    </details>`}
    <details>
      <summary>Wie entstehen die Szenarien?</summary>
      <p>Mit Budget zeigt die durchgezogene Linie den Plan, die blau gestrichelte die Schätzung. Ohne Plan folgt die Hauptlinie der Schätzung. Die grüne und die orange Fläche zeigen geringere und höhere Ausgaben rund um die Schätzung.
      </p>
      ${(d.forecast.openingReserved > 0 || points.some((p) => p.reserved > 0)) && h`<p>Die violette Linie zeigt, wie viel vom prognostizierten Kontostand nach Reservierungen bleibt. Abgezogen werden virtuelle Sparbeträge und gegebenenfalls bereits für den Folgemonat reserviertes Gehalt. Tippe auf einen Tag, um die Beträge zu sehen.</p>`}
      ${bandExplanation(model)}
      <p>Der Abstand bleibt auf die geschätzten variablen Ausgaben begrenzt. Die orange Fläche ist keine Untergrenze. Der tatsächliche Kontostand kann darunter liegen.</p>
    </details>
    ${accuracyPanel()}
  </article>`
}
