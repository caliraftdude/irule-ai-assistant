#!/usr/bin/env python3
"""
F5 XC AI Assistant Query API File Analyzer
Processes files through F5 Distributed Cloud AI Assistant Query API
"""

import argparse
import asyncio
import logging
import os
import re
import sys
from pathlib import Path
from typing import Optional
import aiohttp

logger = logging.getLogger(__name__)

def strip_html(html_text: str) -> str:
    """Convert HTML to plain text"""
    # Replace common HTML entities
    text = html_text.replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')
    text = text.replace('&quot;', '"').replace('&frasl;', '/').replace('<sup>', '^').replace('</sup>', '')
    text = text.replace('<sub>', '_').replace('</sub>', '')
    
    # Replace block elements with newlines
    text = re.sub(r'</?(p|div|br|li|h\d)[^>]*>', '\n', text)
    text = re.sub(r'</(ol|ul)>', '\n', text)
    text = re.sub(r'<(ol|ul)[^>]*>', '\n', text)
    
    # Remove remaining HTML tags
    text = re.sub(r'<[^>]+>', '', text)
    
    # Clean up whitespace
    text = re.sub(r'\n\s*\n+', '\n\n', text)
    text = text.strip()
    
    return text

class XCQueryClient:
    """F5 XC AI Assistant Query API Client"""
    
    def __init__(self, api_key: str, tenant: str, namespace: str = "system"):
        self.api_key = api_key
        self.tenant = tenant
        self.namespace = namespace
        self.base_url = f"https://{tenant}.console.ves.volterra.io/api/gen-ai/namespaces/{namespace}"
        self.max_retries = 3
        self.retry_status_codes = {429, 500, 503, 504}
    
    @property
    def headers(self) -> dict:
        return {
            "Authorization": f"APIToken {self.api_key}",
            "Content-Type": "application/json"
        }
    
    async def query(self, content: str, session: aiohttp.ClientSession) -> dict:
        """Send query to AI Assistant API with retry logic"""
        url = f"{self.base_url}/query"
        payload = {
            "current_query": content,
            "namespace": self.namespace
        }
        
        for attempt in range(1, self.max_retries + 1):
            try:
                async with session.post(url, json=payload, headers=self.headers) as response:
                    if response.status == 200:
                        result = await response.json()
                        logger.debug(f"Query successful (attempt {attempt})")
                        return result
                    
                    if response.status in self.retry_status_codes and attempt < self.max_retries:
                        wait_time = 2 ** attempt
                        logger.warning(f"Status {response.status}, retrying in {wait_time}s (attempt {attempt}/{self.max_retries})")
                        await asyncio.sleep(wait_time)
                        continue
                    
                    error_text = await response.text()
                    logger.error(f"API error {response.status}: {error_text}")
                    raise RuntimeError(f"API request failed with status {response.status}")
                    
            except aiohttp.ClientError as e:
                if attempt < self.max_retries:
                    wait_time = 2 ** attempt
                    logger.warning(f"Connection error: {e}, retrying in {wait_time}s (attempt {attempt}/{self.max_retries})")
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(f"Connection failed after {self.max_retries} attempts: {e}")
                    raise
        
        raise RuntimeError(f"Query failed after {self.max_retries} attempts")


async def process_file(file_path: Path, client: XCQueryClient, session: aiohttp.ClientSession, output_dir: Path, suffix: str) -> dict:
    """Process a single file through the API"""
    logger.info(f"Processing: {file_path.name}")
    
    try:
        content:str = f"Explain\n{file_path.read_text(encoding='utf-8')}"
        logger.debug(f"Read {len(content)} characters from {file_path.name}")
    except Exception as e:
        logger.error(f"Failed to read {file_path.name}: {e}")
        return {"file": file_path.name, "status": "read_error", "error": str(e)}
    
    try:
        result = await client.query(content, session)
        logger.debug(f"Received response for {file_path.name}")
    except Exception as e:
        logger.error(f"API query failed for {file_path.name}: {e}")
        return {"file": file_path.name, "status": "api_error", "error": str(e)}

    # Extract generic_response summary and convert HTML to text
    try:
        if 'generic_response' in result and 'summary' in result['generic_response']:
            summary_html = result['generic_response']['summary']
            output_content = strip_html(summary_html)
        else:
            logger.warning(f"No generic_response found for {file_path.name}, using raw result")
            output_content = str(result)
    except Exception as e:
        logger.warning(f"Failed to extract summary from {file_path.name}: {e}, using raw result")
        output_content = str(result)

    output_file = output_dir / f"{file_path.stem}{suffix}{file_path.suffix}"

    try:
        output_file.write_text(output_content, encoding='utf-8')
        logger.info(f"Wrote analysis to: {output_file.name}")
    except Exception as e:
        logger.error(f"Failed to write {output_file.name}: {e}")
        return {"file": file_path.name, "status": "write_error", "error": str(e)}
    
    return {"file": file_path.name, "status": "success", "output": output_file.name}


async def process_files(
    source_dir: Path, output_dir: Path, client: XCQueryClient, suffix: str, max_concurrent: int = 3, rate_limit_seconds: float = 20.0) -> list:
    """Process all files in source directory with rate limiting and concurrency control"""
    files = [f for f in source_dir.iterdir() if f.is_file()]
    
    if not files:
        logger.error(f"No files found in {source_dir}")
        return []
    
    logger.info(f"Found {len(files)} files to process")
    logger.info(f"Rate limit: 1 request per {rate_limit_seconds}s, Max concurrent: {max_concurrent}")
    
    semaphore = asyncio.Semaphore(max_concurrent)
    last_request_time = [0.0]  # Mutable container for closure
    
    async def rate_limited_process(file_path: Path, session: aiohttp.ClientSession) -> dict:
        """Process file with rate limiting and concurrency control"""
        async with semaphore:
            # Calculate wait time to enforce rate limit
            current_time = asyncio.get_event_loop().time()
            time_since_last = current_time - last_request_time[0]

            if time_since_last < rate_limit_seconds:
                wait_time = rate_limit_seconds - time_since_last
                logger.debug(f"Rate limiting: waiting {wait_time:.1f}s before {file_path.name}")
                await asyncio.sleep(wait_time)
            
            last_request_time[0] = asyncio.get_event_loop().time()
            return await process_file(file_path, client, session, output_dir, suffix)
    
    async with aiohttp.ClientSession() as session:
        tasks = [rate_limited_process(f, session) for f in files]
        results = await asyncio.gather(*tasks, return_exceptions=True)
    
    return results


def setup_logging(debug: bool = False):
    """Configure logging for the application"""
    level = logging.DEBUG if debug else logging.INFO
    format_str = '%(levelname)s - %(message)s' if not debug else '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    logging.basicConfig(level=level, format=format_str)


def parse_args() -> argparse.Namespace:
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(description="Analyze files using F5 XC AI Assistant Query API", formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    
    parser.add_argument('-s', '--source', type=Path, required=True, help="Source directory containing files to analyze") 
    parser.add_argument('-d', '--destination', type=Path, required=True, help="Destination directory for analysis results")   
    parser.add_argument('-x', '--suffix', type=str, default='_analysis', help="Suffix to append to analyzed file names")
    parser.add_argument('-k', '--api-key', type=str, help="F5 XC API key (overrides F5_XC_API_KEY env var)")
    parser.add_argument('-t', '--tenant', type=str, required=True, help="F5 XC tenant name" )
    parser.add_argument('-n', '--namespace', type=str, default='system', help="F5 XC namespace")
    parser.add_argument('-c', '--max-concurrent', type=int, default=3, help="Maximum concurrent requests in-flight")
    parser.add_argument('-r', '--rate-limit', type=float, default=20.0, help="Minimum seconds between requests")
    parser.add_argument('--debug', action='store_true', help="Enable debug logging")
    
    return parser.parse_args()


async def main():
    """Main application entry point"""
    args = parse_args()
    setup_logging(args.debug)
    logger.info("F5 XC AI Assistant Query API File Analyzer")
    
    # Check API key
    api_key = args.api_key or os.getenv('F5_XC_API_KEY')

    if not api_key:
        logger.error("API key not found. Set F5_XC_API_KEY environment variable or use --api-key")
        sys.exit(1)
    
    # Validate source directory
    if not args.source.exists():
        logger.error(f"Source directory does not exist: {args.source}")
        sys.exit(1)
    
    if not args.source.is_dir():
        logger.error(f"Source path is not a directory: {args.source}")
        sys.exit(1)
    
    files = list(args.source.iterdir())

    if not files or not any(f.is_file() for f in files):
        logger.error(f"No files found in source directory: {args.source}")
        sys.exit(1)
    
    # Create destination directory
    try:
        args.destination.mkdir(parents=True, exist_ok=True)
        logger.info(f"Output directory: {args.destination}")
    except Exception as e:
        logger.error(f"Failed to create destination directory: {e}")
        sys.exit(1)
    
    # Initialize client
    client = XCQueryClient(api_key, args.tenant, args.namespace)
    logger.info(f"Configured for tenant: {args.tenant}, namespace: {args.namespace}")
    
    # Process files
    results = await process_files(
        args.source,
        args.destination,
        client,
        args.suffix,
        args.max_concurrent,
        args.rate_limit
    )
    
    # Summary
    success_count = sum(1 for r in results if isinstance(r, dict) and r.get('status') == 'success')
    logger.info(f"Completed: {success_count}/{len(results)} files processed successfully")
    
    if success_count < len(results):
        sys.exit(1)

if __name__ == "__main__":
    try:
        asyncio.run( main() )
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        sys.exit(130)
    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
        sys.exit(1)