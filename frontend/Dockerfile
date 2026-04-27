# Use Node 20 LTS (compatible with Next.js 14)
FROM node:20-alpine

WORKDIR /app

# Install pnpm (optional) - using npm here for simplicity
# Install dependencies
COPY package.json package-lock.json ./
RUN npm install

COPY . .

EXPOSE 3000

CMD ["npm", "run", "dev"]
