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


# -----------------------------------------------------------------------------
# Templates for HTML
# -----------------------------------------------------------------------------
INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>iRule Analysis Index</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            line-height: 1.6;
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            background-color: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #333;
            border-bottom: 3px solid #0066cc;
            padding-bottom: 10px;
            margin-bottom: 30px;
        }}
        .stats {{
            background-color: #f8f9fa;
            padding: 15px;
            border-left: 4px solid #0066cc;
            margin-bottom: 30px;
            font-weight: 500;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
        }}
        th {{
            background-color: #0066cc;
            color: white;
            padding: 12px;
            text-align: left;
            font-weight: 600;
        }}
        td {{
            padding: 12px;
            border-bottom: 1px solid #e0e0e0;
        }}
        tr:hover {{
            background-color: #f8f9fa;
        }}
        a {{
            color: #0066cc;
            text-decoration: none;
            font-weight: 500;
        }}
        a:hover {{
            text-decoration: underline;
        }}
        .error-true {{
            color: #dc3545;
            font-weight: bold;
        }}
        .error-false {{
            color: #28a745;
            font-weight: bold;
        }}
        .error-unknown {{
            color: #6c757d;
            font-style: italic;
        }}
        .error-msg {{
            font-family: monospace;
            font-size: 0.9em;
            color: #666;
            max-width: 400px;
            word-wrap: break-word;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>iRule Analysis Index</h1>
        
        <div class="stats">
            Total Reports: {length_successful_results}
        </div>
        
        <table>
            <thead>
                <tr>
                    <th>iRule Name</th>
                    <th>Error Status</th>
                    <th>Error Message</th>
                </tr>
            </thead>
            <tbody>
                {content_rows}
            </tbody>
        </table>
    </div>
</body>
</html>"""

OUTPUT_CONTENT = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Analysis: {filename}</title>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/styles/github.min.css">
    <script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/highlight.min.js"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/languages/tcl.min.js"></script>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            line-height: 1.6;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            background-color: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #333;
            border-bottom: 3px solid #0066cc;
            padding-bottom: 10px;
            margin-bottom: 20px;
        }}
        h2 {{
            color: #0066cc;
            margin-top: 30px;
            margin-bottom: 15px;
        }}
        .metadata {{
            background-color: #f8f9fa;
            padding: 15px;
            border-left: 4px solid #0066cc;
            margin: 20px 0;
            font-family: monospace;
        }}
        .metadata-item {{
            margin: 5px 0;
        }}
        .error-true {{
            color: #dc3545;
            font-weight: bold;
        }}
        .error-false {{
            color: #28a745;
            font-weight: bold;
        }}
        .code-container {{
            margin: 20px 0;
            position: relative;
        }}
        pre {{
            margin: 0;
            border-radius: 4px;
            overflow-x: auto;
        }}
        pre code {{
            display: block;
            padding: 15px !important;
            line-height: 1.5;
            font-size: 13px;
            font-family: 'Monaco', 'Menlo', 'Consolas', monospace;
        }}
        .hljs {{
            background: #f6f8fa;
        }}
        .analysis-section {{
            margin-top: 30px;
        }}
        code {{
            background-color: #f4f4f4;
            padding: 2px 6px;
            border-radius: 3px;
            font-family: 'Courier New', monospace;
        }}
        ol, ul {{
            padding-left: 25px;
        }}
        li {{
            margin-bottom: 8px;
        }}
        small {{
            color: #666;
            display: block;
            margin-top: 30px;
            padding-top: 20px;
            border-top: 1px solid #e0e0e0;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div style="margin-bottom: 20px;">
            <a href="index.html" style="color: #0066cc; text-decoration: none; font-weight: 500;">← Back to Index</a>
        </div>
        
        <h1>iRule Analysis: {filename}</h1>
        
        <h2>Analyzed iRule</h2>
        <div class="code-container">
            <pre><code class="language-tcl">{irule}</code></pre>
        </div>
        
        <div class="metadata">
            <div class="metadata-item">
                <strong>is_error:</strong> <span class="{error_message}">{iserror}</span>
            </div>
            <div class="metadata-item">
                <strong>error:</strong> {error_message}
            </div>
        </div>
        
        <div class="analysis-section">
            <h2>Analysis</h2>
            {summary}
        </div>
    </div>
    
    <script>
        hljs.highlightAll();
    </script>
</body>
</html>"""

# -----------------------------------------------------------------------------
# Routines for manipulating html and output
# -----------------------------------------------------------------------------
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


def extract_irule_code(current_query: str) -> str:
    """Extract and clean iRule code from current_query"""
    if not current_query:
        return ""
    
    # Find where "ltm rule" starts (case-insensitive)
    match = re.search(r'ltm rule', current_query, re.IGNORECASE)

    if match:
        code = current_query[match.start():]
    else:
        # If "ltm rule" not found, just remove "Explain Explain\n" prefix if present
        code = re.sub(r'^Explain\s+Explain\s*\n', '', current_query, flags=re.IGNORECASE)
    
    # Clean up escaped characters
    code = code.replace('\\n', '\n').replace("\\'", "'")
    
    return code.strip()


def escape_html(text: str) -> str:
    """Escape HTML special characters"""
    return (text.replace('&', '&amp;')
                .replace('<', '&lt;')
                .replace('>', '&gt;')
                .replace('"', '&quot;')
                .replace("'", '&#39;'))

# -----------------------------------------------------------------------------
# XC Query Client
# Class to encapsulate the code necessary for processing a request to XC
# -----------------------------------------------------------------------------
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
        return {"Authorization": f"APIToken {self.api_key}", "Content-Type": "application/json"}
    
    async def query(self, content: str, session: aiohttp.ClientSession) -> dict:
        """Send query to AI Assistant API with retry logic"""
        url = f"{self.base_url}/query"
        payload = {"current_query": content, "namespace": self.namespace}
        
        # Attempt to post a query, allow for max_retries if there are errors and capture errors.
        # await to allow other tasks to start and finish while requests are in-flight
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
        
        # If we get here, we were unable to get a request out at all and should raise a runtime error (poassible network failure or bad endpoint)
        raise RuntimeError(f"Query failed after {self.max_retries} attempts")


# -----------------------------------------------------------------------------
# main processing routines
# process_files is the 'outer loop' and manages the semaphore for concurrency
# while process_file is where the bulk of the work is performed to process.
# -----------------------------------------------------------------------------
async def process_file(file_path: Path, client: XCQueryClient, session: aiohttp.ClientSession, output_dir: Path, suffix: str) -> dict:
    """Process a single file through the API"""
    logger.info(f"Processing: {file_path.name}")
    
    try:
        content:str = f"Explain {file_path.read_text(encoding='utf-8')}"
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
    
    # Initialize error tracking variables
    is_error = None
    error_msg = None
    
    # Extract all relevant fields from response
    try:
        if 'generic_response' in result:
            generic_resp = result['generic_response']
            summary_html = generic_resp.get('summary', '')
            is_error = generic_resp.get('is_error', False)
            error_msg = generic_resp.get('error', 'None')
            
            # Extract and clean current_query
            current_query = result.get('current_query', '')
            irule_code = extract_irule_code(current_query)
            irule_code_escaped = escape_html(irule_code)
            
            # Log error status if present
            if is_error:
                logger.error(f"API returned error for {file_path.name}: is_error={is_error}, error={error_msg}")
            elif error_msg and error_msg != 'None':
                logger.warning(f"API response has error field for {file_path.name}: {error_msg}")

            # Generate output content from template            
            output_content = OUTPUT_CONTENT.format(filename=file_path.name, 
                                                   irule=irule_code_escaped, 
                                                   is_error=is_error, 
                                                   error_message=escape_html(str(error_msg)), error_flag='error-true' if is_error else 'error-false', 
                                                   iserror=is_error, 
                                                   summary=summary_html )


            output_file = output_dir / f"{file_path.stem}{suffix}.html"
            
        else:
            logger.warning(f"No generic_response found for {file_path.name}, using raw result")
            output_content = str(result)
            output_file = output_dir / f"{file_path.stem}{suffix}{file_path.suffix}"
            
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
    
    return {
        "file": file_path.name,
        "status": "success",
        "output": output_file.name,
        "is_error": is_error,
        "error_msg": error_msg
    }


async def process_files(source_dir: Path, output_dir: Path, client: XCQueryClient, suffix: str, max_concurrent: int=3, rate_limit_seconds: float=20.0) -> list:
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


def generate_index_html(results: list, output_dir: Path) -> None:
    """Generate index.html with links to all analysis reports"""
    logger.info("Generating index.html")
    
    # Filter successful results and sort by filename
    successful_results = [
        r for r in results 
        if isinstance(r, dict) and r.get('status') == 'success'
    ]
    successful_results.sort(key=lambda x: x.get('file', ''))
    
    # Build table rows
    table_rows = []
    for result in successful_results:
        filename = result.get('file', 'Unknown')
        output_file = result.get('output', '')
        is_error = result.get('is_error', 'N/A')
        error_msg = result.get('error_msg', 'None')
        
        # Determine error status styling
        if is_error is True:
            error_class = 'error-true'
            error_display = 'True'
        elif is_error is False:
            error_class = 'error-false'
            error_display = 'False'
        else:
            error_class = 'error-unknown'
            error_display = 'N/A'
        
        # Escape error message for HTML
        error_msg_escaped = escape_html(str(error_msg)) if error_msg else 'None'
        
        row = f"""
            <tr>
                <td><a href="{output_file}">{escape_html(filename)}</a></td>
                <td class="{error_class}">{error_display}</td>
                <td class="error-msg">{error_msg_escaped}</td>
            </tr>"""
        table_rows.append(row)
    
    # Generate index.html from template
    index_html = INDEX_HTML.format( length_successful_results=len(successful_results), content_rows=''.join(table_rows) )

    # Write index.html
    index_path = output_dir / "index.html"
    try:
        index_path.write_text(index_html, encoding='utf-8')
        logger.info(f"Generated index.html with {len(successful_results)} entries")
    except Exception as e:
        logger.error(f"Failed to write index.html: {e}")

# -----------------------------------------------------------------------------
# Housekeeping routines for getting logging and commandline args processed.
# -----------------------------------------------------------------------------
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

# -----------------------------------------------------------------------------
# main
# Main entry point into the progream
# -----------------------------------------------------------------------------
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
    results = await process_files(args.source, args.destination, client, args.suffix, args.max_concurrent, args.rate_limit)
    
    # Generate index.html
    generate_index_html(results, args.destination)
    
    # Summary
    success_count = sum(1 for r in results if isinstance(r, dict) and r.get('status') == 'success')
    logger.info(f"Completed: {success_count}/{len(results)} files processed successfully")
    
    if success_count < len(results):
        sys.exit(1)


# -----------------------------------------------------------------------------
# Obligatory script magic..
# -----------------------------------------------------------------------------
if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        sys.exit(130)
    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
        sys.exit(1)