import { Search } from "lucide-react";
import { useDeferredValue, useState } from "react";
import { EmptyState, ErrorState, Loading } from "@/components/common";
import { GameCard } from "@/components/game-card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { type Game, useApi, type ZoneSlug } from "@/lib/api";
import { ZONES } from "@/lib/format";

const CATEGORIES = [
  ["", "Барлығы"],
  ["shooter", "Шутер"],
  ["battle-royale", "Королдік шайқас"],
  ["moba", "MOBA"],
  ["action", "Экшен"],
  ["sandbox", "Құмсалғыш"],
  ["sport", "Спорт"],
];

export default function GamesPage() {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [zone, setZone] = useState("all");
  const params = new URLSearchParams({ search: useDeferredValue(search) });
  if (category) params.set("category", category);
  if (zone !== "all") params.set("zone", zone);
  const games = useApi<Game[]>(`/games?${params}`, { keepPrevious: true });
  const reset = () => {
    setSearch("");
    setCategory("");
    setZone("all");
  };

  return (
    <div className="page pt-10">
      <h1>Ойындар</h1>
      <p className="text-muted-foreground mt-2">
        Клуб компьютерлеріне орнатылған ойындар және әрқайсысына қолайлы аймақ.
      </p>
      <div className="my-8 flex flex-wrap items-center gap-3">
        <div className="relative w-full sm:w-72">
          <Search className="text-muted-foreground absolute top-1/2 left-3 size-4 -translate-y-1/2" />
          <Input
            type="search"
            aria-label="Ойын іздеу"
            placeholder="Атауы немесе жанры"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            className="pl-9"
          />
        </div>
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Санат">
          {CATEGORIES.map(([id, label]) => (
            <Button
              key={id}
              size="sm"
              variant={category === id ? "default" : "secondary"}
              aria-pressed={category === id}
              onClick={() => setCategory(id)}
            >
              {label}
            </Button>
          ))}
        </div>
        <Select value={zone} onValueChange={setZone}>
          <SelectTrigger aria-label="Ұсынылатын аймақ" className="w-44 lg:ml-auto">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Барлық аймақ</SelectItem>
            {(Object.keys(ZONES) as ZoneSlug[]).map((slug) => (
              <SelectItem key={slug} value={slug}>
                {ZONES[slug].short}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      {games.isPending && <Loading rows={6} className="sm:grid-cols-2 lg:grid-cols-3" />}
      {games.error && <ErrorState message={games.error.message} retry={() => void games.refetch()} />}
      {games.data?.length === 0 && (
        <EmptyState title="Мұндай ойын табылмады">
          <Button variant="secondary" onClick={reset}>
            Сүзгілерді тазалау
          </Button>
        </EmptyState>
      )}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {games.data?.map((game) => <GameCard key={game.id} game={game} />)}
      </div>
    </div>
  );
}
