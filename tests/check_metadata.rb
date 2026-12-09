require "json"
require "yaml"

config = YAML.safe_load(File.read("gridpin/config.yaml"))
dockerfile = File.read("gridpin/Dockerfile")
engine_version = dockerfile[%r{FROM ghcr\.io/gridpin/gridpin:engine-([\d.]+)@sha256:}, 1]
arm_version = dockerfile[%r{github\.com/gridpin/gridpin/releases/download/v([\d.]+)/gridpin-aarch64-}, 1]
abort "GridPin engine image and ARM64 archive must use the same release" unless engine_version && engine_version == arm_version

country_codes = config.fetch("schema").fetch("countries").keys.sort
defaults = config.fetch("options").fetch("countries")
abort "Country switches and defaults differ" unless defaults.keys.sort == country_codes && defaults.values.all?(false)
abort "Expected Community and custom data sources" unless config.fetch("schema").fetch("source") == "list(community|custom)"

Dir.glob("gridpin/translations/*.yaml").each do |file|
  fields = YAML.safe_load(File.read(file)).dig("configuration", "countries", "fields")
  abort "Country switches are missing in #{file}" unless fields.keys.sort == country_codes
end

registry = JSON.parse($stdin.read)
abort "App countries differ from the engine release" unless registry.map { |item| item.fetch("code") }.sort == country_codes
