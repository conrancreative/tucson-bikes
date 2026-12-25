// Run against a local Vite preview with the GIS snapshot and Valhalla running.
import {readFileSync} from 'node:fs'
import {test,expect} from '@playwright/test'
test.use({channel:'chrome',viewport:{width:390,height:844},permissions:['geolocation'],
  geolocation:{latitude:32.2658946,longitude:-110.9135474},launchOptions:{args:['--enable-unsafe-swiftshader']}})

test.beforeEach(async({page})=>{
  await page.route('https://tiles.openfreemap.org/**',r=>r.fulfill({json:{
    version:8,sources:{},layers:[{id:'background',type:'background'}]
  }}))
})

test('plan, compare, navigate and review feedback on mobile',async({page})=>{
  const errors=[]
  page.on('pageerror',error=>errors.push(error.message))
  await page.route('**/api/product-events',route=>{
    const {events}=route.request().postDataJSON()
    return route.fulfill({json:{accepted_event_ids:events.map(e=>e.event_id)}})
  })
  await page.goto('http://127.0.0.1:4173/routes/')
  const handle=page.locator('#handle')
  await expect(handle).toHaveAttribute('aria-expanded','false')
  await handle.click()
  await page.getByRole('button',{name:'Try an example'}).click()
  const cards=page.locator('.cards button')
  await expect(cards.first()).toBeVisible({timeout:20000})
  expect(await cards.count()).toBeGreaterThan(1)
  await expect(cards.first()).toContainText(/~\d+% low-stress/)
  await expect(cards.first().locator('.stress-bar')).toHaveAttribute('aria-label',/\d+%/)
  for(const mode of ['balanced','fastest']){
    const response=page.waitForResponse(r=>r.url().endsWith('/route'))
    await page.locator('[data-mode='+mode+']').click()
    const r=await response
    expect(r.request().postDataJSON().preset).toBe(mode)
    expect((await r.json()).feedback_token).toBeTruthy()
    await expect(page.locator('.cards [aria-current=true]')).toBeVisible()
  }
  await page.getByRole('button',{name:'GO',exact:true}).click()
  await expect(page.locator('#turn p')).toContainText('ahead')
  await page.getByRole('button',{name:'End',exact:true}).click()
  await page.getByRole('button',{name:'Give feedback'}).click()
  await expect(page.locator('#feedback-trip-note')).toContainText('exact trip points')
  await page.selectOption('#feedback-issue','worked_well')
  await page.selectOption('#feedback-experience','map_review')
  await page.click('#feedback-submit')
  await expect(page.locator('#feedback-preview')).toBeVisible()
  await page.click('#close-feedback')
  await page.click('#swap')
  await expect(page.locator('#end')).toHaveValue('Tucson Hop Shop')
  await page.click('#layers')
  for(const id of ['stations','thefts','wards'])await page.check('#'+id)
  await page.keyboard.press('Escape')
  const sheet=page.locator('#sheet')
  await expect(sheet).toHaveAttribute('data-detent','half')
  await handle.click()
  await expect(sheet).toHaveAttribute('data-detent','full')
  await handle.click()
  await expect(sheet).toHaveAttribute('data-detent','peek')
  await expect(page.locator('#body')).toBeHidden()
  expect(errors).toEqual([])
})

test('proposed upgrades sit over existing streets and start hidden',async({page})=>{
  const copper={type:'Feature',geometry:{type:'LineString',coordinates:[[-110.956,32.254],[-110.93,32.254]]},
    properties:{street:'East Copper Street',facility_type:'Bike Route'}}
  await page.route('**/api/bike-routes',r=>r.fulfill({json:{routes:{features:[copper]}}}))
  await page.goto('http://127.0.0.1:4173/routes/')
  const toggle=page.getByRole('checkbox',{name:'Proposed bike projects'})
  const title=page.locator('.station-popup strong')
  // East Copper at the initial 390 x 844 camera position.
  const inspect=async name=>{
    await expect(async()=>{
      await page.mouse.click(296,279)
      await expect(title).toHaveText(name,{timeout:400})
    }).toPass({timeout:6000})
  }
  await page.click('#layers')
  await expect(toggle).not.toBeChecked()
  await toggle.check()
  await page.click('#close-layers')
  await inspect('Flower / Copper Bike Boulevard')
  await expect(page.locator('.station-popup small')).toHaveText('Proposed upgrade · Not yet built')
  await page.click('#layers')
  await toggle.uncheck()
  await page.click('#close-layers')
  await expect(title).toHaveCount(0)
  await inspect('East Copper Street')
})

test('preview a Chill Route and follow GO past the campus waypoint on mobile',async({page})=>{
  const catalog=JSON.parse(readFileSync(new URL('../web/data/chill-routes.json',import.meta.url),'utf8'))
  const ride=catalog.find(r=>r.id==='market-to-himmel')
  // Drive the same GPS watch through two fixes without restarting navigation.
  await page.addInitScript(()=>{
    navigator.geolocation.watchPosition=success=>{
      window.rideFix=([latitude,longitude])=>success({coords:{latitude,longitude,accuracy:5,heading:90}})
      return 1
    }
    navigator.geolocation.clearWatch=()=>{delete window.rideFix}
  })
  await page.goto('http://127.0.0.1:4173/routes/')
  await page.getByRole('button',{name:'Chill Routes',exact:true}).click()
  const list=page.locator('#chill-list')
  await expect(list.getByRole('button')).toHaveCount(catalog.length)
  await list.getByRole('button',{name:ride.name}).click()
  await expect(page.locator('#results [aria-current=true] .route-name')).toHaveText(ride.name)
  await expect(page.locator('.chill-notes')).toContainText(ride.summary)
  await expect(page.locator('#summary-time')).toHaveText(/\d+ min · \d+\.\d mi/)
  await expect(page.locator('#low-stress')).toHaveText(/~\d+% Low-Stress/)
  await expect(page.locator('.route-breakdown')).toContainText(/\d+%/)
  await page.locator('.directions summary').click()
  const turns=await page.locator('.directions li').allTextContents()
  expect(turns.length).toBeGreaterThan(3)
  await page.getByRole('button',{name:'GO',exact:true}).click()
  const banner=page.locator('#turn')
  await expect(banner).toBeVisible()
  await page.evaluate(point=>window.rideFix(point),ride.waypoints[0])
  await expect(banner.locator('strong')).toHaveText(turns[1])
  await expect(banner.locator('p')).toContainText('ahead')
  await page.evaluate(point=>window.rideFix(point),ride.waypoints[1])
  await expect(banner.locator('strong')).toHaveText(turns[3])
  await expect(banner.locator('p')).toContainText('ahead')
  await page.getByRole('button',{name:'End',exact:true}).click()
  await expect(banner).toBeHidden()
  await expect(page.locator('.route-name')).toHaveText(ride.name)
  await page.locator('#chill-back').click()
  await expect(list).toBeVisible()
  await page.getByRole('button',{name:'Plan a ride',exact:true}).click()
  await expect(page.locator('#end')).toBeVisible()
})
