// Run against a local Vite preview with the GIS snapshot and Valhalla running.
import {test,expect} from '@playwright/test'
test.use({channel:'chrome',viewport:{width:390,height:844},permissions:['geolocation'],
  geolocation:{latitude:32.2658946,longitude:-110.9135474},launchOptions:{args:['--enable-unsafe-swiftshader']}})

test('plan, compare, navigate and review feedback on mobile',async({page})=>{
  const errors=[]
  page.on('pageerror',error=>errors.push(error.message))
  await page.route('**/api/product-events',route=>{
    const {events}=route.request().postDataJSON()
    return route.fulfill({json:{accepted_event_ids:events.map(e=>e.event_id)}})
  })
  await page.goto('http://127.0.0.1:4173/routes/')
  await page.getByText('Try an example').click()
  const cards=page.locator('.cards button')
  await expect(cards.first()).toBeVisible({timeout:20000})
  expect(await cards.count()).toBeGreaterThan(1)
  await expect(cards.first()).toContainText('Loop / boulevards')
  for(const mode of ['balanced','fastest']){
    const response=page.waitForResponse(r=>r.url().endsWith('/route'))
    await page.locator('[data-mode='+mode+']').click()
    const r=await response
    expect(r.request().postDataJSON().preset).toBe(mode)
    expect((await r.json()).feedback_token).toBeTruthy()
    await expect(page.locator('.cards [aria-current=true]')).toBeVisible()
  }
  await page.getByText('Start ride').click()
  await expect(page.locator('#turn p')).toContainText('ahead')
  await page.getByText('End ride').click()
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
  await page.click('#handle')
  await expect(page.locator('#body')).toBeHidden()
  expect(errors).toEqual([])
})

test('proposed upgrades sit over existing streets and start hidden',async({page})=>{
  await page.route('https://tiles.openfreemap.org/**',r=>r.fulfill({json:{
    version:8,sources:{},layers:[{id:'background',type:'background'}]
  }}))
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
