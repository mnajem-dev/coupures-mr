const path = require("path");
const { getDefaultConfig } = require("expo/metro-config");

const config = getDefaultConfig(__dirname);
// Metro ne lit que mobile/ par défaut : on lui ouvre aussi design/ pour importer design/tokens.ts.
config.watchFolders = [...(config.watchFolders ?? []), path.resolve(__dirname, "../design")];

module.exports = config;
