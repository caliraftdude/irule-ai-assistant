# F5 Distributed Cloud AI Assistant Query API File Analyzer

## Introduction

The F5 Distributed Cloud (XC) platform includes an AI Assistant that can analyze and provide insights on various configuration elements, particularly iRules. While the AI Assistant is accessible through the F5 XC Console web interface, there are scenarios where batch processing multiple files programmatically is more efficient than manually submitting them one at a time through the UI. This is especially true for organizations with large iRule libraries that need to be audited, analyzed, or migrated.

This article explores a Python-based solution for batch analyzing files through the F5 XC AI Assistant Query API. The resulting code is intended to be production-ready while maintaining clarity for those who want to understand the implementation. The code handles asynchronous processing, rate limiting, retry logic, and generates professional HTML reports with syntax highlighting.

Before diving into the code, we'll provide an overview of the tools and technologies used. If you are familiar with these, feel free to skip ahead.

## Assumptions and Prerequisites

There are a few technology assumptions that should be mentioned:

1. **Python 3.8+**: The solution uses Python 3.8 or higher, specifically leveraging asyncio and aiohttp for asynchronous operations. The type hinting uses features available in Python 3.8+.

2. **F5 Distributed Cloud Account**: Access to an F5 XC tenant with an active API key is required. The AI Assistant feature must be enabled for your tenant.

3. **Basic Python Knowledge**: A working understanding of Python, including async/await patterns, is helpful but not strictly required to use the script.

4. **Command Line Familiarity**: The tool is designed to be run from the command line with various arguments.

## References and Resources

- F5 Distributed Cloud Documentation: https://docs.cloud.f5.com/
- Python asyncio Documentation: https://docs.python.org/3/library/asyncio.html
- aiohttp Library: https://docs.aiohttp.org/

## Dependencies

The code relies on a minimal set of external dependencies to keep the solution lightweight and maintainable. [lines 7-16]

The imports can be broken down into three categories:

**Standard Library Imports**: These provide core functionality for argument parsing (argparse), asynchronous operations (asyncio), logging, file system operations (os, sys, pathlib), and type hints (typing).

**External Library**: The only external dependency is aiohttp, which provides asynchronous HTTP client functionality. This is critical for making parallel API calls without blocking.

**Regular Expressions**: The re module is used for pattern matching when extracting iRule code from API responses.

The logging module is configured at the module level to provide consistent logging throughout the application, which aids in debugging and monitoring batch operations.

## Design Philosophy

The design of this tool follows several key principles:

1. **Asynchronous Processing**: Multiple files are processed concurrently to minimize total execution time, especially important when rate limits impose waiting periods between requests.

2. **Rate Limiting and Retry Logic**: The API has usage limits, so the code implements both rate limiting (minimum time between requests) and retry logic with exponential backoff for transient failures.

3. **Professional Output**: Generated HTML reports include syntax highlighting for code, responsive design, and a master index for easy navigation.

4. **Error Resilience**: Individual file failures don't stop the entire batch. Errors are logged and tracked, but processing continues.

5. **Configurability**: Command-line arguments provide flexibility for different use cases without modifying code.

## HTML Templates

The code begins with two substantial HTML template strings that define the structure of the output reports. [lines 24-220]

### Index Template

The INDEX_HTML template creates a master index page listing all analyzed files. The template uses modern CSS with:
- Responsive layout centered on the page
- Professional color scheme using F5's brand blue (#0066cc)
- Table-based layout with hover effects
- Color-coded error status indicators (red for errors, green for success)

The template includes placeholders (`{length_successful_results}` and `{content_rows}`) that are populated at runtime using Python's string formatting.

### Output Content Template

The OUTPUT_CONTENT template defines individual analysis report pages. This template is more complex and includes:
- Integration with Highlight.js for TCL syntax highlighting via CDN
- Back navigation link to return to the index
- Three main sections: the analyzed iRule code, metadata (error status), and the analysis results
- Responsive design matching the index page styling

Both templates use double curly braces (`{{` and `}}`) in CSS blocks to escape Python's format string syntax, while single braces are used for actual placeholders.

## Core Classes and Functions

### The XCQueryClient Class

The XCQueryClient class encapsulates all interaction with the F5 XC API. [lines 222-299]

The class is initialized with three parameters: the API key, tenant name, and namespace. These are used to construct the base URL for API calls. The class uses a class-level constant for the API version path to make future updates easier.

The `_build_url` method constructs the complete API endpoint URL by combining the base URL, API path, and the specific endpoint. This centralization ensures consistency across all API calls.

The `query` method is the workhorse of the class. It submits a file's content to the AI Assistant for analysis. The method includes sophisticated retry logic with exponential backoff for handling transient failures. Specifically, it retries on HTTP status codes 429 (rate limit), 500, 503, and 504, which typically indicate temporary service issues.

The retry logic implements exponential backoff: the first retry waits 2 seconds, the second waits 4 seconds, the third waits 8 seconds, with a maximum of 3 retry attempts. This prevents overwhelming the API while giving transient issues time to resolve.

### Helper Functions

Two utility functions support the main processing: [lines 301-330]

**escape_html**: This function converts special HTML characters to their entity equivalents, preventing HTML injection and ensuring code displays correctly in the browser. This is critical when displaying user-provided iRule code that may contain angle brackets, quotes, or ampersands.

**extract_irule_code**: This function performs the important task of extracting the actual iRule code from the query text. The AI Assistant API includes the submitted code in its response, but it may have extra wrapper text like "Explain Explain\n" that needs to be stripped. The function searches for the "ltm rule" marker (case-insensitive) that indicates the start of the actual iRule code, then cleans up escaped characters to restore the original formatting.

### File Processing Pipeline

The `process_file` function handles the analysis of a single file from start to finish. [lines 332-453]

The function begins by reading the file content and constructing a query string. It then calls the API through the XCQueryClient and waits for the response.

Upon receiving a response, the function extracts several key pieces of information:
- `summary_html`: The AI's analysis in HTML format
- `is_error`: A boolean indicating if the AI detected an error
- `error_msg`: Any error message from the analysis
- `current_query`: The original query text for extracting the iRule code

The function then generates a complete HTML document using the OUTPUT_CONTENT template, incorporating:
- The extracted and HTML-escaped iRule code
- Metadata about error status
- The AI's analysis

A critical design decision was made to generate complete HTML documents rather than plain text. This provides a professional, easily shareable output that can be opened directly in any web browser without additional processing. The HTML includes embedded CSS and links to CDN-hosted JavaScript for syntax highlighting, making each report self-contained.

Error handling is comprehensive. If the API call fails, the function returns a status dictionary indicating the failure. If file writing fails, this is also captured and returned. On success, the function returns a dictionary containing the file name, status, output filename, error flag, and error message for use in index generation.

### Parallel Processing with Rate Limiting

The `process_files` function orchestrates the parallel processing of multiple files while respecting rate limits. [lines 456-488]

This function demonstrates sophisticated use of Python's asyncio capabilities. It creates a Semaphore with the maximum concurrent request limit, ensuring no more than the specified number of requests are in flight simultaneously. This prevents overwhelming the API or the local system.

The rate limiting implementation tracks the timestamp of the last request in a mutable list (necessary for closure scope). Before each request, it calculates how long to wait to maintain the minimum time between requests. If insufficient time has passed, the function sleeps before proceeding.

A nested async function, `rate_limited_process`, wraps the actual file processing with both concurrency control (via the semaphore) and rate limiting (via the timing logic). This ensures that even as multiple files are processed in parallel, the rate limit is respected globally across all concurrent operations.

The function uses `asyncio.gather` to run all file processing tasks in parallel, collecting results as they complete. The `return_exceptions=True` parameter ensures that if one file fails, others can still complete successfully.

### Index Generation

The `generate_index_html` function creates the master index page after all files have been processed. [lines 491-541]

This function filters the results to include only successfully processed files and sorts them alphabetically for easy navigation. For each file, it extracts the error status and message, applies appropriate CSS classes for color coding, and builds an HTML table row.

The error status display logic handles three cases:
- `True`: Displayed in red as an error
- `False`: Displayed in green as success  
- Other values (None, etc.): Displayed in gray as "N/A"

All error messages are HTML-escaped before inclusion to prevent any injection issues. The function then assembles the complete index HTML using the INDEX_HTML template and writes it to the output directory.

An important consideration: the function logs but doesn't fail if index generation fails. Since individual analysis reports have already been created, the failure to generate an index shouldn't invalidate the entire batch operation.

## Configuration and Execution

### Logging Setup

The `setup_logging` function configures the application's logging behavior. [lines 546-550]

In debug mode, log messages include timestamps, module names, and detailed context. In normal mode, only the log level and message are displayed, keeping output clean and focused. This dual-mode approach helps during development while maintaining professionalism in production use.

### Command-Line Argument Parsing

The `parse_args` function defines all command-line options for the script. [lines 553-567]

Required arguments include:
- `--source`: The directory containing files to analyze
- `--destination`: Where to write HTML reports
- `--tenant`: The F5 XC tenant name

Optional arguments provide fine-grained control:
- `--suffix`: Customize the filename suffix (default: "_analysis")
- `--api-key`: Override the environment variable for API key
- `--namespace`: Specify a non-default namespace
- `--max-concurrent`: Control parallel request limit (default: 3)
- `--rate-limit`: Set minimum seconds between requests (default: 20)
- `--debug`: Enable verbose logging

The use of `ArgumentDefaultsHelpFormatter` ensures the help output shows default values, making the tool more self-documenting.

### Main Function

The `main` function ties everything together and serves as the application entry point. [lines 573-624]

The function follows a clear sequence:

1. **Parse Arguments and Setup**: Command-line arguments are processed and logging is configured.

2. **API Key Validation**: The function checks for an API key from either the command-line argument or the F5_XC_API_KEY environment variable, failing fast if neither is provided.

3. **Source Directory Validation**: Multiple checks ensure the source directory exists, is actually a directory, and contains files. This prevents wasted API calls on invalid input.

4. **Destination Directory Creation**: The output directory is created if it doesn't exist, with proper error handling.

5. **Client Initialization**: An XCQueryClient instance is created with the validated credentials.

6. **Batch Processing**: All files are processed asynchronously via `process_files`, with results collected.

7. **Index Generation**: The master index HTML is created from the results.

8. **Summary Reporting**: Success statistics are logged, and the script exits with a non-zero code if any files failed to process.

The entire main function is wrapped as an async function and executed via `asyncio.run()`, which handles the event loop management automatically.

### Script Entry Point

The final section handles script execution. [lines 630-638]

The standard `if __name__ == "__main__"` check ensures the code only runs when executed directly, not when imported as a module. The main coroutine is wrapped in a try-except block that handles:
- `KeyboardInterrupt`: Graceful shutdown with exit code 130 (standard for interrupt)
- General exceptions: Logged with full traceback before exiting with code 1

This provides clean handling of both user interruptions and unexpected errors.

## Usage Examples

### Basic Usage

The simplest invocation processes all files in a directory:

```bash
python main.py -s ./irules -d ./analysis -t mytenant
```

This assumes the F5_XC_API_KEY environment variable is set.

### Advanced Usage with Custom Settings

For larger batches with higher concurrency:

```bash
python main.py \
    --source ./irules \
    --destination ./reports \
    --tenant mytenant \
    --api-key abc123... \
    --namespace production \
    --max-concurrent 5 \
    --rate-limit 15.0 \
    --debug
```

This configuration:
- Allows 5 concurrent requests
- Waits minimum 15 seconds between requests
- Uses the production namespace
- Enables debug logging

### Environment Variable Setup

For secure API key management:

```bash
export F5_XC_API_KEY="your-api-key-here"
python main.py -s ./irules -d ./reports -t mytenant
```

## Design Decisions and Tradeoffs

Several design decisions were made during development that are worth discussing:

### Async vs. Sync

The choice to use asyncio and aiohttp rather than synchronous requests significantly improves performance when processing multiple files. With a 20-second rate limit, processing 10 files synchronously would take 200 seconds minimum. With async processing and a concurrency limit of 3, the same batch completes in approximately 67 seconds.

### HTML Output

Generating complete HTML documents rather than plain text or JSON provides several benefits:
- Reports can be opened directly in any browser
- Syntax highlighting makes code easier to read
- Professional appearance suitable for sharing with stakeholders
- Self-contained files that don't require additional tools

The tradeoff is larger file sizes and the inability to easily parse the output programmatically. For automated pipelines needing structured data, the API response JSON could be saved alongside the HTML.

### Error Handling Philosophy

The code takes a "continue on error" approach where individual file failures don't stop batch processing. This is appropriate for large batch operations where a single problematic file shouldn't prevent analysis of hundreds of others. However, errors are logged and reflected in the exit code, allowing CI/CD pipelines to detect partial failures.

### Rate Limiting Implementation

The rate limiting is implemented at the application level rather than relying on API responses. This is a courtesy to the API service and helps avoid triggering rate limit errors in the first place. The exponential backoff on retries provides an additional safety mechanism for transient issues.

## Potential Enhancements

While the current implementation is production-ready, several enhancements could be considered for specific use cases:

1. **JSON Output Option**: Add a flag to save the raw API JSON responses alongside HTML reports for programmatic consumption.

2. **Filter by File Type**: Currently processes all files in the source directory. Could add filtering by extension or pattern.

3. **Progress Indicator**: For large batches, a progress bar (using a library like tqdm) could improve user experience.

4. **Resume Capability**: Save processing state to allow resuming after interruption, useful for very large batches.

5. **Configurable Templates**: Allow users to provide custom HTML templates for different styling or structure.

6. **Parallel Directory Processing**: Support processing multiple source directories in a single run.

7. **Report Comparison**: Generate a diff view when analyzing the same files multiple times.

## Conclusion

This tool demonstrates how to effectively interact with REST APIs in Python while handling common challenges like rate limiting, error recovery, and parallel processing. The asynchronous architecture allows efficient batch processing, while the HTML output provides professional, shareable results.

The code is structured to be both usable as-is for immediate needs and adaptable for integration into larger automation workflows. Whether you're performing a one-time audit of your iRule library or building this into a CI/CD pipeline, the tool provides a solid foundation for programmatic interaction with the F5 XC AI Assistant.

For organizations with large configuration libraries, this approach to batch analysis can save significant time compared to manual, web-based processing while maintaining the quality and insights provided by the AI Assistant.
