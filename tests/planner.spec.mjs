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
