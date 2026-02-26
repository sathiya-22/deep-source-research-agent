import os
import json
import asyncio
import google.generativeai as genai
from tools import search_duckduckgo, scrape_url

async def generate_queries(topic: str, model) -> list[str]:
    prompt = f"Generate 3 distinct search queries to comprehensively research the topic: '{topic}'. Return ONLY a JSON list of strings, e.g. [\"query 1\", \"query 2\", \"query 3\"]."
    response = await model.generate_content_async(prompt)
    try:
        text = response.text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.endswith("```"):
            text = text[:-3]
        queries = json.loads(text.strip())
        return queries[:3]
    except Exception as e:
        print("Error parsing queries:", e)
        return [f"{topic} overview", f"{topic} latest news", f"{topic} analysis"]

async def execute_search_and_scrape(queries: list[str], status_callback=None):
    all_results = []
    
    # 1. Search concurrently for all queries
    search_tasks = [search_duckduckgo(q, num_results=3) for q in queries]
    search_results_list = await asyncio.gather(*search_tasks)
    
    seen_urls = set()
    urls_to_scrape = []
    
    for i, q_results in enumerate(search_results_list):
        if status_callback:
            status_callback(f"Query '{queries[i]}' returned {len(q_results)} results.")
        for r in q_results:
            if 'href' in r and r['href'] not in seen_urls:
                seen_urls.add(r['href'])
                urls_to_scrape.append({"title": r.get('title', ''), "url": r['href'], "snippet": r.get('body', '')})

    if status_callback:
        status_callback(f"Found {len(urls_to_scrape)} unique URLs to scrape.")

    # 2. Scrape concurrently
    scrape_tasks = [scrape_url(item['url']) for item in urls_to_scrape]
    scraped_texts = await asyncio.gather(*scrape_tasks)
    
    scraped_data = []
    for i, text in enumerate(scraped_texts):
        if text and len(text.strip()) > 100:  
            scraped_data.append({
                "title": urls_to_scrape[i]['title'],
                "url": urls_to_scrape[i]['url'],
                "content": text[:5000] # Limit length to preserve context window
            })
            if status_callback:
                status_callback(f"✅ Scraped: {urls_to_scrape[i]['url']}")
        else:
            if status_callback:
                status_callback(f"❌ Failed/Blocked: {urls_to_scrape[i]['url']}")

    return scraped_data

async def audit_findings(scraped_data: list[dict], model) -> str:
    context = ""
    for item in scraped_data:
        context += f"Source: {item['url']}\nTitle: {item['title']}\nContent: {item['content']}...\n\n"
    
    if not context.strip():
        return "No sufficient data found to audit."

    prompt = f"""
    Analyze the following scraped information for contradictions, missing context, or biased language.
    Cross-reference the sources and point out any discrepancies.
    Be concise but specific about which sources have contradictions or biases.
    
    Context:
    {context}
    """
    response = await model.generate_content_async(prompt)
    return response.text

async def synthesize_report(topic: str, audit_results: str, scraped_data: list[dict], model) -> str:
    context = ""
    for item in scraped_data:
        context += f"Source: {item['url']}\nTitle: {item['title']}\nContent: {item['content']}...\n\n"
        
    prompt = f"""
    Write a comprehensive markdown report on the topic '{topic}' based on the provided context.
    You MUST cite your sources using the URLs provided using inline markdown links.
    You also MUST include a "Confidence Score" (e.g., 85/100) for each major section based on the audit results and the quality of the sources. Note any biases or contradictions mentioned in the audit.
    
    Audit Results:
    {audit_results}
    
    Context:
    {context}
    """
    response = await model.generate_content_async(prompt)
    return response.text

async def run_research(topic: str, update_status_callback):
    api_key = os.getenv("GEMINI_API_KEY")
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('gemini-3-flash-preview')

    # Step 1: Plan
    update_status_callback("Step 1: Planning (Generating Queries)...")
    queries = await generate_queries(topic, model)
    update_status_callback(f"Generated queries:\n" + "\n".join([f"- {q}" for q in queries]))
    
    # Step 2: Search & Scrape
    update_status_callback("\nStep 2: Searching & Scraping...")
    scraped_data = await execute_search_and_scrape(queries, update_status_callback)
    if not scraped_data:
        update_status_callback("Failed to find any substantial content.")
        return "Research failed: No content could be scraped."
        
    update_status_callback(f"\nSuccessfully scraped {len(scraped_data)} sources.\nStep 3: Auditing Findings...")
    
    # Step 3: Audit
    audit_results = await audit_findings(scraped_data, model)
    update_status_callback("Audit complete. Analyzing contradictions and bias.")
    
    # Step 4: Synthesize
    update_status_callback("\nStep 4: Synthesizing Final Report...")
    final_report = await synthesize_report(topic, audit_results, scraped_data, model)
    update_status_callback("Report generated successfully.")
    
    return final_report
