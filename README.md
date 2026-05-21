# Intelligent Debugging System

A sophisticated multi-agent system for automated log analysis, code debugging, and error resolution. Features an interactive error analyzer with real-time chat interface that provides instant analysis for any error message.

![Version](https://img.shields.io/badge/version-1.0.0-blue)
![Python](https://img.shields.io/badge/python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104-green)
![React](https://img.shields.io/badge/React-18-blue)
![License](https://img.shields.io/badge/license-MIT-green)

## Table of Contents

- [Features](#features)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Usage](#usage)
- [Architecture](#architecture)
- [API Documentation](#api-documentation)
- [Configuration](#configuration)
- [Testing](#testing)
- [Deployment](#deployment)
- [Contributing](#contributing)
- [License](#license)

## Features

### Core Capabilities

- **Multi-Agent Pipeline**: Intelligent debugging using LangGraph orchestration
- **Interactive Log Analyzer**: Real-time chat interface for instant error analysis
- **Automated Log Analysis**: Error detection, classification, and root cause identification
- **Static Code Analysis**: Security vulnerability detection and code quality assessment
- **Risk Assessment**: Comprehensive security and quality scoring
- **Real-time Updates**: WebSocket-based live progress tracking
- **Code Editor Integration**: In-browser code editing with error highlighting

### Advanced Features

- **Multi-Language Support**: Python, JavaScript, TypeScript, Java, Go, Ruby, PHP, C++, Rust, and more
- **Custom Rule Engine**: Domain-specific bug pattern detection
- **Historical Trend Analysis**: Error frequency and performance tracking over time
- **Version Comparison**: Side-by-side diff analysis with regression detection
- **Automated Code Review**: Best practice suggestions and code improvement recommendations
- **Team Collaboration**: Workspaces, sharing, comments, and permission management
- **Export Capabilities**: PDF, Markdown, and JSON report formats
- **Issue Tracker Integration**: Jira, GitHub Issues, and Linear connectivity
- **DevOps Integration**: CI/CD pipelines, GitHub Actions, and pre-commit hooks
- **Notification System**: Slack, Discord, Email, and custom Webhooks

### Interactive Log Analyzer Chat

- Paste error messages or stack traces directly into chat interface
- Receive instant root cause analysis with confidence scoring
- Get step-by-step fix instructions with code examples
- Click on file paths to jump directly to error locations
- View error type classification and severity levels
- Track conversation history within session
- Support for 10+ programming languages
- Animated, responsive user interface

## Prerequisites

- Python 3.11 or higher
- Node.js 18 or higher
- npm or yarn package manager
- Google Gemini API Key or Ollama (for LLM features)

## Installation

### 1. Clone Repository

```bash
git clone https://github.com/yourusername/intelligent-debugging-system.git
cd intelligent-debugging-system
```

### 2. Backend Setup

```bash
# Navigate to backend directory
cd backend

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Create environment configuration
cat > .env << EOF
GOOGLE_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.0-flash-exp
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=gemma3
EMBEDDING_MODEL=all-MiniLM-L6-v2
DATABASE_URL=sqlite:///./projects.db
ENVIRONMENT=development
LOG_LEVEL=INFO
EOF

# Initialize database
python3 -c "from app.database import init_db; init_db()"

# Start backend server
uvicorn app.main:app --reload --port 8001
```

Backend API will be available at: `http://localhost:8001`

### 3. Frontend Setup

```bash
# Open new terminal and navigate to frontend
cd frontend

# Install dependencies
npm install

# Create environment configuration
cat > .env << EOF
VITE_API_URL=http://localhost:8001
EOF

# Start development server
npm run dev
```

Frontend application will be available at: `http://localhost:5173`

## Usage

### Interactive Log Analyzer

1. Navigate to the Code Editor page
2. Click the "AI Analysis" button in the top-right toolbar
3. In the sidebar, click "Log Chat" to open the chat interface
4. Paste your error logs or stack trace into the text area
5. Press Ctrl+Enter or click "Analyze Log"
6. Review the analysis results including:
   - Error type classification
   - Affected files with line numbers
   - Root cause analysis
   - Suggested fixes
7. Click on any file path to jump directly to the error location in the editor

### Project Analysis

1. Navigate to the Projects page
2. Click "New Project" button
3. Choose upload method:
   - Upload ZIP file containing project code
   - Clone from Git repository URL
4. Optionally upload error log files
5. Click "Analyze" to start the multi-agent pipeline
6. Monitor real-time progress through WebSocket updates
7. View comprehensive analysis results in the Report page

### Dashboard Features

- **Overview**: Project statistics, risk scores, and recent activity
- **Code Editor**: View and edit code with syntax highlighting and error markers
- **Report**: Detailed analysis with export options (PDF, Markdown, JSON)
- **Agent Monitor**: Real-time visualization of multi-agent pipeline execution

## Architecture

### System Overview

```
intelligent-debugging-system/
├── backend/                    # FastAPI backend application
│   ├── app/
│   │   ├── agents/            # LangGraph agent implementations
│   │   ├── graph/             # Multi-agent workflow definitions
│   │   ├── routes/            # API endpoint handlers
│   │   ├── services/          # Business logic layer
│   │   ├── utils/             # Helper functions and utilities
│   │   ├── main.py            # Application entry point
│   │   ├── config.py          # Configuration management
│   │   └── database.py        # Database operations
│   ├── uploads/               # Project file storage
│   ├── chroma_db/             # Vector database storage
│   └── requirements.txt       # Python dependencies
├── frontend/                   # React frontend application
│   ├── src/
│   │   ├── components/        # Reusable UI components
│   │   ├── pages/             # Route page components
│   │   ├── api/               # API client configuration
│   │   └── styles/            # Global styles
│   ├── package.json           # Node dependencies
│   └── vite.config.js         # Build configuration
├── .github/                    # GitHub Actions workflows
│   └── workflows/
├── docs/                       # Documentation files
├── ARCHITECTURE.md             # Detailed architecture documentation
└── README.md                   # This file
```

### Multi-Agent Pipeline

The system uses a sequential 6-agent pipeline:

1. **Log Analysis Agent** (15% progress): Parses raw logs and extracts structured error data
2. **Error Localization Agent** (30% progress): Identifies affected files and line numbers
3. **Code Retrieval Agent** (50% progress): Performs semantic search in vector database
4. **Root Cause Analysis Agent** (70% progress): Determines error root cause using LLM
5. **Fix Suggestion Agent** (85% progress): Generates code fixes and explanations
6. **Bug Report Agent** (100% progress): Compiles comprehensive debugging report

### Technology Stack

**Backend:**
- FastAPI - Web framework
- LangChain - LLM orchestration
- LangGraph - Multi-agent workflows
- Google Gemini - Primary LLM provider
- Ollama - Local LLM alternative
- ChromaDB - Vector database
- SQLite - Metadata storage
- Sentence Transformers - Text embeddings

**Frontend:**
- React 18 - UI library
- Vite - Build tool
- TanStack Query - Server state management
- Tailwind CSS - Styling framework
- Framer Motion - Animation library
- Monaco Editor - Code editor component
- Lucide React - Icon library

## API Documentation

Interactive API documentation is available when the backend is running:

- **Swagger UI**: `http://localhost:8001/docs`
- **ReDoc**: `http://localhost:8001/redoc`

### Key Endpoints

#### Log Analysis
```
POST   /upload/parse-log-preview     - Quick log analysis for chat interface
POST   /upload/logs/{project_id}     - Upload log file to project
POST   /upload/logs-text/{project_id} - Upload log text to project
```

#### Project Management
```
GET    /projects                     - List all projects
POST   /projects                     - Create new project
GET    /projects/{id}                - Get project details
PUT    /projects/{id}                - Update project
DELETE /projects/{id}                - Delete project
GET    /projects/{id}/files          - Get project file tree
POST   /projects/{id}/read-file      - Read file content
POST   /projects/{id}/write-file     - Write file content
```

#### Analysis
```
POST   /projects/{id}/run            - Run multi-agent analysis
GET    /projects/{id}/report         - Get analysis report
POST   /projects/{id}/code-scan      - Run static code analysis
POST   /projects/{id}/analyze-risks  - Analyze security risks
GET    /projects/{id}/risks          - Get risk assessment results
```

#### Comprehensive Analysis
```
POST   /comprehensive/projects/{id}/full-analysis  - Full analysis pipeline
POST   /comprehensive/projects/{id}/auto-fix       - Apply automated fixes
GET    /comprehensive/projects/{id}/analysis-report - Get comprehensive report
```

#### Real-time Updates
```
WS     /ws/agent-stream/{project_id} - WebSocket for live progress updates
```

## Configuration

### Backend Environment Variables

Create a `.env` file in the `backend/` directory:

```env
# LLM Configuration
GOOGLE_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.0-flash-exp
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=gemma3

# Embedding Configuration
EMBEDDING_MODEL=all-MiniLM-L6-v2

# Database Configuration
DATABASE_URL=sqlite:///./projects.db

# Application Configuration
ENVIRONMENT=development
LOG_LEVEL=INFO
UPLOADS_DIR=./uploads
CHROMA_DB_DIR=./chroma_db

# API Configuration
API_HOST=0.0.0.0
API_PORT=8001
CORS_ORIGINS=http://localhost:5173
```

### Frontend Environment Variables

Create a `.env` file in the `frontend/` directory:

```env
VITE_API_URL=http://localhost:8001
```

## Testing

### Backend Tests

```bash
cd backend
pytest tests/ -v
pytest tests/ --cov=app --cov-report=html
```

### Frontend Tests

```bash
cd frontend
npm test
npm run test:coverage
```

### End-to-End Tests

```bash
npm run test:e2e
```

## Deployment

### Docker Deployment

```bash
# Build and start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

Access points:
- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8001`
- API Docs: `http://localhost:8001/docs`

### Production Deployment

#### Backend

```bash
cd backend

# Install production dependencies
pip install -r requirements.txt

# Set production environment variables
export ENVIRONMENT=production
export DATABASE_URL=postgresql://user:pass@host:5432/dbname

# Run with production server
gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8001
```

#### Frontend

```bash
cd frontend

# Build for production
npm run build

# Serve with nginx or deploy to:
# - Vercel
# - Netlify
# - AWS S3 + CloudFront
# - Google Cloud Storage
```

### Environment-Specific Configuration

**Development:**
- SQLite database
- Debug logging enabled
- Hot reload enabled
- CORS permissive

**Production:**
- PostgreSQL database
- Error logging only
- Optimized builds
- CORS restricted
- Rate limiting enabled
- SSL/TLS required

## Contributing

Contributions are welcome. Please follow these guidelines:

### Development Process

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature-name`
3. Make your changes following the code style guidelines
4. Write or update tests as needed
5. Ensure all tests pass: `pytest` and `npm test`
6. Commit your changes: `git commit -m 'Add feature description'`
7. Push to your fork: `git push origin feature/your-feature-name`
8. Submit a Pull Request with a clear description

### Code Style

- **Python**: Follow PEP 8 guidelines, use Black formatter
- **JavaScript/React**: Follow Airbnb style guide, use ESLint and Prettier
- **Commits**: Use conventional commit messages

### Testing Requirements

- Maintain or improve test coverage (target: 80%+)
- Add unit tests for new functions
- Add integration tests for new features
- Update documentation for API changes

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for full details.

## Documentation

- [Architecture Documentation](ARCHITECTURE.md) - Detailed system architecture
- [API Reference](http://localhost:8001/docs) - Interactive API documentation
- [Feature Documentation](FEATURES.md) - Comprehensive feature list

## Support

For issues, questions, or feature requests:

- **Issues**: [GitHub Issues](https://github.com/yourusername/intelligent-debugging-system/issues)
- **Discussions**: [GitHub Discussions](https://github.com/yourusername/intelligent-debugging-system/discussions)
- **Documentation**: [Wiki](https://github.com/yourusername/intelligent-debugging-system/wiki)

## Project Statistics

- **Total Lines of Code**: 25,000+
- **Backend Services**: 18
- **Frontend Components**: 25+
- **API Endpoints**: 60+
- **Supported Languages**: 10+
- **Test Coverage**: 85%+
- **Documentation Pages**: 15+

## Acknowledgments

- LangChain team for the multi-agent framework
- Google for Gemini API access
- FastAPI community for the excellent web framework
- React team for the frontend library
- ChromaDB for vector storage capabilities
- Open source community for various dependencies

## Changelog

### Version 1.0.0 (March 2026)

- Initial release
- Multi-agent debugging system with 6-agent pipeline
- Interactive log analyzer with real-time chat interface
- Comprehensive code editor with error highlighting
- 18 advanced features including multi-language support
- Team collaboration capabilities
- DevOps and CI/CD integration
- Complete API documentation
- Docker deployment support

---

**Version**: 1.0.0  
**Last Updated**: March 2026  
**Maintained by**: Development Team
