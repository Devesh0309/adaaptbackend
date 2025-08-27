#!/bin/bash

echo "🗄️  Setting up PostgreSQL for Adaapt AI Knowledge Base"
echo "=================================================="

# Check if PostgreSQL is installed
if command -v psql &> /dev/null; then
    echo "✅ PostgreSQL found"
else
    echo "📦 Installing PostgreSQL via Homebrew..."
    if command -v brew &> /dev/null; then
        brew install postgresql@15
        brew services start postgresql@15
    else
        echo "❌ Homebrew not found. Please install PostgreSQL manually:"
        echo "   https://www.postgresql.org/download/macosx/"
        exit 1
    fi
fi

echo "🔧 Setting up database and user..."

# Create database and user
psql postgres << EOF
-- Create user
CREATE USER adaapt WITH PASSWORD 'password';

-- Create database
CREATE DATABASE adaapt_kb OWNER adaapt;

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE adaapt_kb TO adaapt;

-- Connect to the database and grant schema privileges
\c adaapt_kb
GRANT ALL ON SCHEMA public TO adaapt;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO adaapt;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO adaapt;

\q
EOF

if [ $? -eq 0 ]; then
    echo "✅ Database setup complete!"
    echo ""
    echo "Database connection details:"
    echo "  Host: localhost"
    echo "  Port: 5432"
    echo "  Database: adaapt_kb"
    echo "  User: adaapt"
    echo "  Password: password"
    echo ""
    echo "🚀 You can now run: uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"
else
    echo "❌ Database setup failed. You may need to:"
    echo "  1. Start PostgreSQL: brew services start postgresql@15"
    echo "  2. Connect as superuser: psql postgres"
    echo "  3. Run the commands manually"
fi 