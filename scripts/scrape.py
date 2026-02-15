import asyncio
import json
import random
import os
import datetime
from camoufox.async_api import AsyncCamoufox

# ATS Sources for Dorking
ATS_SOURCES = [
    "site:jobs.ashbyhq.com",
    "site:jobs.lever.co",
    "site:apply.workable.com",
    "site:bamboohr.com/jobs",
    "site:smartrecruiters.com",
    "site:jobvite.com",
    "site:boards.greenhouse.io"
]

# Dynamic date for "after:" tag (1 week ago)
one_week_ago = (datetime.date.today() - datetime.timedelta(days=7)).strftime("%Y-%m-%d")
KEYWORDS = f'"data science" "remote" after:{one_week_ago}'

async def main():
    jobs = []
    
    # Try to load existing jobs to avoid duplicates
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
            base_query = f'{source} {KEYWORDS}'
            print(f"--- Searching: {base_query} ---")
            
            # Pagination loop (up to 3 pages per source)
            for page_num in range(3): 
                start_param = f"&start={page_num * 10}" if page_num > 0 else ""
                search_url = f"https://www.google.com/search?q={base_query}{start_param}"
                
                print(f"  -> Page {page_num + 1}")
                
                try:
                    await page.goto(search_url)
                    
                    # Handle consent (naive)
                    try:
                        if await page.is_visible("text=Alle akzeptieren"):
                            await page.click("text=Alle akzeptieren")
                        elif await page.is_visible("text=Accept all"):
                            await page.click("text=Accept all")
                    except:
                        pass
                        
                    await page.wait_for_selector("div.g", timeout=8000)
                    
                    # Extract Links
                    links = await page.evaluate('''() => {
                        return Array.from(document.querySelectorAll("div.g a")).map(a => a.href)
                            .filter(href => !href.includes("google.com"));
                    }''')
                    
                    if not links:
                        print("    No more results found.")
                        break

                    unique_links = list(set(links))
                    
                    for link in unique_links:
                        if link in existing_urls:
                            continue
                            
                        print(f"    Scraping: {link}")
                        try:
                            await page.goto(link, timeout=25000)
                            await asyncio.sleep(2)
                            
                            job_data = await page.evaluate('''() => {
                                const title = document.querySelector("h1, h2")?.innerText || document.title;
                                const company = document.querySelector("a[href*='/company'], .company-name, .logo img, header img")?.alt || "Unknown"; 
                                const location = document.body.innerText.match(/Remote|United States|Europe|London|San Francisco/i)?.[0] || "Unknown";
                                const description = document.body.innerText.substring(0, 500).replace(/\\n/g, " ") + "...";
                                
                                return { title, company, location, description, url: window.location.href };
                            }''')
                            
                            # Add Source metadata
                            clean_source = source.replace("site:", "").replace("/jobs", "")
                            job_data['source_ats'] = clean_source
                            job_data['date_added'] = datetime.date.today().isoformat()
                            
                            # Basic validation: ensure title/desc matches "data" or "science" loosely
                            text_content = (job_data['title'] + job_data['description']).lower()
                            if "data" in text_content or "science" in text_content or "machine learning" in text_content:
                                jobs.append(job_data)
                                existing_urls.add(link)
                            else:
                                print(f"    Skipping irrelevant page: {job_data['title']}")

                            await asyncio.sleep(random.uniform(2, 4))
                            
                        except Exception as e:
                            print(f"    Error scraping {link}: {e}")

                    # Random delay between search pages
                    await asyncio.sleep(random.uniform(3, 6))
                
                except Exception as e:
                    print(f"  Search page failed: {e}")
                    break

    # Save to JSON
    os.makedirs("data", exist_ok=True)
    with open("data/jobs.json", "w") as f:
        json.dump(jobs, f, indent=4)
        
    print(f"Done! Total jobs: {len(jobs)}")

if __name__ == "__main__":
    asyncio.run(main())
