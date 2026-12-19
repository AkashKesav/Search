import { readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const root = resolve(__dirname, "..", "..");
const specPath = resolve(root, "openapi.json");
const outPath = resolve(__dirname, "..", "src", "lib", "api-types.ts");

const spec = JSON.parse(readFileSync(specPath, "utf8"));
const schemas = spec.components?.schemas ?? {};

function tsPrimitive(type, schema) {
  if (schema?.enum) {
    return schema.enum.map((value) => JSON.stringify(value)).join(" | ");
  }
  if (type === "string") return "string";
  if (type === "number" || type === "integer") return "number";
  if (type === "boolean") return "boolean";
  if (type === "null") return "null";
  if (type === "array") return `${tsType(schema.items)}[]`;
  return "unknown";
}

function tsType(schema) {
  if (!schema) return "unknown";
  if (schema.$ref) return schema.$ref.split("/").pop();
  if (schema.anyOf) {
    return schema.anyOf.map((item) => tsType(item)).join(" | ");
  }
  if (Array.isArray(schema.type)) {
    return schema.type.map((type) => tsPrimitive(type, schema)).join(" | ");
  }
  if (schema.enum) return tsPrimitive(schema.type, schema);
  if (schema.type === "array") return `${tsType(schema.items)}[]`;
  if (schema.type === "object") {
    if (schema.properties) {
      const required = new Set(schema.required ?? []);
      const lines = Object.entries(schema.properties).map(([name, prop]) => {
        const key = /^[A-Za-z_$][A-Za-z0-9_$]*$/.test(name) ? name : JSON.stringify(name);
        return `  ${key}${required.has(name) ? "" : "?"}: ${tsType(prop)};`;
      });
      return `{\n${lines.join("\n")}\n}`;
    }
    if (schema.additionalProperties) {
      const valueSchema = schema.additionalProperties === true ? {} : schema.additionalProperties;
      return `Record<string, ${tsType(valueSchema)}>`;
    }
    return "Record<string, unknown>";
  }
  return tsPrimitive(schema.type, schema);
}

const blocks = [
  "// Generated from openapi.json by scripts/generate-api.mjs. Do not edit manually.",
  "",
];

for (const name of Object.keys(schemas).sort()) {
  blocks.push(`export interface ${name} ${tsType(schemas[name])}`);
  blocks.push("");
}

writeFileSync(outPath, blocks.join("\n"), "utf8");
console.log(`Generated ${outPath} from ${specPath}`);
