// Compact the metadata suffix on generated test runs. The original name stays searchable.
export function projectTitle(name: string): string {
  return name.replace(/ · [\w.-]+ · (\d{2})(\d{2})-(\d{2})(\d{2})\d{2}$/, " · $1/$2 $3:$4");
}
