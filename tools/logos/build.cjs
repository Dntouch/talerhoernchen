// Render the local artwork once. The app only needs the finished PNG files.
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')
const { tiles, symbols } = require('./palette.cjs')

const root = path.resolve(__dirname, '../../talerhoernchen/static')
const sources = path.join(__dirname, 'sources')
const output = path.join(root, 'logos')
const ink = {
  jet: '#003a82',
  tui: '#d40e22',
  ups: '#ffb500',
  spotify: '#17231f',
  klarna: '#17231f',
  dhl: '#17231f',
  deutschepost: '#17231f',
  netflix: '#ff1624',
}
const types = { '.svg': 'svg+xml', '.png': 'png', '.jpg': 'jpeg' }

async function build() {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM || undefined })
  try {
    const page = await browser.newPage({ viewport: { width: 128, height: 128 } })
    await page.route('**/*', (route) => route.abort())
    const sprite = fs.readFileSync(path.join(root, 'icons.svg'), 'utf8')
    await page.setContent(`
      <meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
      <style>
        body { margin: 8px; background: white; }
        main { width: 112px; height: 112px; display: grid; place-items: center; overflow: hidden; }
        img { width: 112px; height: 112px; object-fit: contain; }
        i { width: 90px; height: 90px; mask: center / contain no-repeat; }
        svg { width: 68px; height: 68px; fill: none; stroke: white; stroke-width: 1.8;
              stroke-linecap: round; stroke-linejoin: round; }
        .tile, #picnic, #dps, #toros, #huk24, #hyland, #schuelerhilfe, #weselmed { border-radius: 24px; }
        #aboutyou, #arag, #axa, #disneyplus, #fraenk, #hornbach, #norma, #simonmobile, #tegut {
          border-radius: 24px;
        }
        #adac, #adobestock, #alditalk, #bolt, #comdirect, #dak, #devk, #europcar, #ing,
        #lidlconnect, #octopus, #otelo, #pizzahut, #postbank, #roller, #rtlplus, #rwe,
        #sixt, #tk, #wolt, #xxxlutz { border-radius: 24px; }
        #allego, #backwerk, #berlyn, #bufkes, #comet, #debeka, #defretpot, #hansemerkur,
        #houseofu, #immergruen, #landal, #mars, #obelink, #orderyoyo, #princenkeet,
        #senec, #spangenberg, #stettler, #tibber, #vreehorst { border-radius: 24px; }
        #diesued, #ming, #myminifactory, #strauss { border-radius: 24px; }
        #easynews, #lichtburg, #perfunctio, #premiumkino, #residenz { border-radius: 24px; background: #192435; }
        #perfunctio { background: #342d6d; }
        #easynews { background: #3467db; }
        #easynews img, #lichtburg img, #perfunctio img, #premiumkino img, #residenz img { width: 100px; }
        #praxisterai { background: #b82181; border-radius: 24px; }
        #praxisterai img { height: 112px; }
        /* Use the compact mark from horizontal logos. */
        #bartz img { width: 108px; object-fit: cover; object-position: 7.3% center; }
        #fairparken img, #kaiserberg img { object-fit: cover; object-position: left; }
        #fairparken img { height: 92px; }
        #helios img { width: 82px; object-fit: cover; object-position: left; }
        #hirschvoerde img { clip-path: polygon(0 0, 100% 0, 83% 100%, 0 100%); }
        #hubertusvoerde img { height: 200px; object-fit: cover; object-position: 84.4% top;
                              margin-block: -12px -76px; clip-path: circle(55px at 56px 68px); }
        #galeria img, #jdsports img, #haftpflichtkasse img,
        #eisprinzessin img, #maseizik img { object-fit: cover; object-position: left; }
        #baederservice img { height: 55px; object-fit: cover; object-position: left; }
        #gar img { height: 54px; object-fit: cover; object-position: left; }
        #hallesche img { height: 212px; object-fit: cover; align-self: start; clip-path: inset(0 0 52%); }
        #muelheim img { height: 172px; object-fit: cover; object-position: left; margin-block: -30px; }
        #spar img { object-fit: cover; object-position: right; }
        #tigerjump img { height: 120px; object-fit: cover; object-position: left; margin-block: -4px; }
        #puzzles { border-radius: 24px; }
        #puzzles img { height: 142px; object-fit: cover; object-position: 5% top; }
        #deutschegiganetz img, #kreiswesel img, #dominos img { object-fit: cover; object-position: left; }
        #drv img { object-fit: cover; object-position: left; }
        #bbbank img { height: 78px; object-fit: cover; object-position: left; }
        #decathlon img { height: 154px; object-fit: cover; object-position: 6% 50%; }
        #schollin img { height: 31px; object-fit: cover; object-position: left; }
        #powerprint img { height: 86px; object-fit: cover; object-position: right; }
        #nordsee img { object-fit: cover; object-position: right; }
        #moviepark img { object-fit: cover; }
        #vattenfall img { object-fit: cover; object-position: right; }
        #weselmed img { height: 100px; object-fit: cover; object-position: right; }
        #weselmed { background: #b6d057; }
        /* The digits in the two-colour HUK24 logo are white. */
        #huk24 { background: #01a1a5; }
        #huk24 img { width: 100px; }
        #dps { background: #80082b; }
        #dps img { height: 52px; object-fit: cover; object-position: left;
                   clip-path: polygon(0 0, 100% 0, 100% 76%, 44% 76%, 44% 100%, 0 100%); }
        /* Only the wordmark at the top of the profile picture belongs in the icon. */
        #toros { background: #c6b293; }
        #toros img { width: 180px; height: 32px; object-fit: cover; object-position: center 8%;
                     margin-inline: -34px; }
      </style>
      <div hidden>${sprite}</div><main></main>`)
    const assets = new Map()
    for (const file of fs.readdirSync(sources).sort()) {
      const { name, ext } = path.parse(file)
      if (!types[ext]) continue
      if (assets.has(name) || symbols[name]) throw Error(`Duplicate logo: ${name}`)
      const data = fs.readFileSync(path.join(sources, file)).toString('base64')
      assets.set(name, { src: `data:image/${types[ext]};base64,${data}`, bg: tiles[name], fg: ink[name] })
    }
    for (const [name, [symbol, bg]] of Object.entries(symbols)) assets.set(name, { symbol, bg })
    fs.mkdirSync(output, { recursive: true })
    for (const [name, asset] of assets) {
      await page.evaluate(
        async ({ name, src, bg, fg, symbol }) => {
          const box = document.querySelector('main')
          box.id = name
          box.className = bg ? 'tile' : ''
          box.style.backgroundColor = bg || ''
          if (symbol) {
            if (!document.getElementById(symbol)) throw Error(`Unknown symbol: ${symbol}`)
            box.innerHTML = `<svg><use href="#${symbol}"></use></svg>`
          } else {
            const img = new Image()
            img.src = src
            await img.decode()
            if (bg) {
              const mask = document.createElement('i')
              mask.style.backgroundColor = fg || 'white'
              mask.style.maskImage = `url("${src}")`
              box.replaceChildren(mask)
            } else box.replaceChildren(img)
          }
        },
        { name, ...asset },
      )
      await page.screenshot({ path: path.join(output, name + '.png') })
    }
    console.log(`Rendered ${assets.size} logos`)
  } finally {
    await browser.close()
  }
}

build().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
