import { integer, sqliteTable, text } from "drizzle-orm/sqlite-core";

// One count per option or role/option pair. No submission IDs, timestamps or contact details.
export const tally = sqliteTable("tally", {
  bucket: text("bucket").primaryKey(),
  votes: integer("votes").notNull().default(0)
});
