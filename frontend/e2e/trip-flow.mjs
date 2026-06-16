const baseUrl = process.env.E2E_BASE_URL || "http://localhost:3000";

async function main() {
  const response = await fetch(baseUrl);
  if (!response.ok) {
    throw new Error(`Frontend returned ${response.status}`);
  }
  const html = await response.text();
  for (const text of ["Khám phá Trung Quốc", "Hồ sơ chuyến đi", "Tạo gợi ý"]) {
    if (!html.includes(text)) {
      throw new Error(`Missing expected UI text: ${text}`);
    }
  }
  console.log(`E2E smoke passed: ${baseUrl}`);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
