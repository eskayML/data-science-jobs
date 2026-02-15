import asyncio
import json
import random
import os
from camoufox.async_api import AsyncCamoufox

# ATS Sources for Dorking
ATS_SOURCES = [
    "site:jobs.ashbyhq.com",
    "site:jobs.lever.co",
    "site:apply.workable.com",
    "site:bamboohr.com/jobs",
    "site:smartrecruiters.com",
    "site:jobvite.com"
]

KEYWORDS = '"data science" "remote" after:2026-02-10'  # Ideally dynamic date (after 1 week ago)

async def main():
    jobs = []
    
    # Try to load existing jobs to avoid duplicates (optional, or just overwrite for weekly fresh start)
    if os.path.exists("data/jobs.json"):
        with open("data/jobs.json", "r") as f:
            try:
                jobs = json.load(f)
            except json.JSONDecodeError:
                jobs = []
                
    existing_urls = {job["url"] for job in jobs}

    async with AsyncCamoufox(headless=True) as browser:
        page = await browser.new_page()
        
        for source in ATS_SOURCES:
            query = f'{source} {KEYWORDS}'
            print(f"--- Searching: {query} ---")
            
            try:
                await page.goto(f"https://www.google.com/search?q={query}")
                
                # Try to handle consent banner if it appears
                try:
                    await page.click("text=Alle akzeptieren", timeout=3000)
                except:
                    pass
                    
                await page.wait_for_selector("div.g", timeout=10000)
                
                # Extract Links
                links = await page.evaluate('''() => {
                    return Array.from(document.querySelectorAll("div.g a")).map(a => a.href)
                        .filter(href => !href.includes("google.com"));
                }''')
                
                print(f"Found {len(links)} potential links for {source}")
                unique_links = list(set(links))[:10]  # Limit to top 10 per source for now
                
                for link in unique_links:
                    if link in existing_urls:
                        print(f"Skipping existing: {link}")
                        continue
                        
                    print(f"Scraping: {link}")
                    try:
                        await page.goto(link, timeout=20000)
                        await asyncio.sleep(2)
                        
                        job_data = await page.evaluate('''() => {
                            const title = document.querySelector("h1, h2")?.innerText || document.title;
                            const company = document.querySelector("a[href*='/company'], .company-name, .logo img, header img")?.alt || "Unknown"; 
                            const location = document.body.innerText.match(/Remote|United States|Europe|London|San Francisco/i)?.[0] || "Unknown";
                            const description = document.body.innerText.substring(0, 500).replace(/\\n/g, " ") + "...";
                            
                            return { title, company, location, description, url: window.location.href };
                        }''')
                        
                        job_data['source_dork'] = source
                        job_data['date_added'] = "2026-02-15" # Mock date or use datetime.now().isoformat()
                        
                        jobs.append(job_data)
                        existing_urls.add(link)
                            
                        await asyncio.sleep(random.uniform(2, 5))
                        
                    except Exception as e:
                        print(f"Error scraping {link}: {e}")
            
            except Exception as e:
                print(f"Search failed for {source}: {e}")

    # Save to JSON
    os.makedirs("data", exist_ok=True)
    with open("data/jobs.json", "w") as f:
        json.dump(jobs, f, indent=4)
        
    print(f"Done! Total jobs: {len(jobs)}")

if __name__ == "__main__":
    asyncio.run(main())
