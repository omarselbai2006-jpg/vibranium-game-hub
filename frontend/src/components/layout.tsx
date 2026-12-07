import { CalendarClock, FlaskConical, LayoutDashboard, LogOut, Menu, Presentation, UserRound } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { api, useAction, useSession } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Avatar } from "./chladni";
import { Logo } from "./common";

const LINKS = [
  ["/booking", "Брондау"],
  ["/games", "Ойындар"],
  ["/qa", "№8 зертханалық жұмыс"],
  ["/defense", "Жобаны қорғау"],
];

function Account() {
  const { user } = useSession();
  const navigate = useNavigate();
  const logout = useAction(() => api("/auth/logout", "POST"), {
    success: "Аккаунттан шықтыңыз",
    onSuccess: () => navigate("/"),
  });
  if (!user) {
    return (
      <Button asChild variant="secondary">
        <Link to="/login">Кіру</Link>
      </Button>
    );
  }
  const go = (path: string) => () => navigate(path);
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        className="focus-visible:ring-ring flex items-center gap-2 rounded-full outline-none focus-visible:ring-2"
        aria-label="Аккаунт мәзірі"
      >
        <span className="hidden max-w-32 truncate text-sm font-medium sm:block">{user.name}</span>
        <Avatar index={user.avatar} />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-60">
        <DropdownMenuLabel className="truncate font-normal">{user.email}</DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={go("/account")}>
          <UserRound /> Жеке кабинет
        </DropdownMenuItem>
        {user.role === "admin" && (
          <>
            <DropdownMenuItem onSelect={go("/admin")}>
              <LayoutDashboard /> Әкімші панелі
            </DropdownMenuItem>
            <DropdownMenuItem onSelect={go("/qa")}>
              <FlaskConical /> QA Testing Center
            </DropdownMenuItem>
          </>
        )}
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={() => logout.mutate(undefined)}>
          <LogOut /> Шығу
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function Layout() {
  const { user } = useSession();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const links = user?.role === "admin" ? [...LINKS, ["/admin", "Әкімші панелі"]] : LINKS;

  // Жаңа Chromium-да scrollTo Promise қайтарады, сондықтан effect оны қайтармауы керек
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#main"
        className="bg-primary fixed top-2 left-2 z-[60] -translate-y-16 rounded-md px-4 py-2 text-white focus:translate-y-0"
      >
        Негізгі мазмұнға өту
      </a>
      <header className="glass sticky top-0 z-40 border-b">
        <div className="page flex h-16 items-center justify-between gap-4">
          <Link to="/" aria-label="VIBRANIUM GAME HUB, басты бет">
            <Logo />
          </Link>
          <nav aria-label="Негізгі мәзір" className="hidden items-center gap-1 lg:flex">
            {links.map(([to, label]) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  cn(
                    "rounded-md px-3 py-2 text-sm font-medium transition-colors",
                    isActive ? "bg-accent text-foreground" : "text-muted-foreground hover:text-foreground",
                  )
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
          <div className="flex items-center gap-2">
            <Account />
            <Sheet open={open} onOpenChange={setOpen}>
              <SheetTrigger asChild>
                <Button variant="ghost" size="icon" className="lg:hidden" aria-label="Мәзірді ашу">
                  <Menu className="size-5" />
                </Button>
              </SheetTrigger>
              <SheetContent className="w-72">
                <SheetHeader>
                  <SheetTitle>Мәзір</SheetTitle>
                  <SheetDescription className="sr-only">Сайт бөлімдері</SheetDescription>
                </SheetHeader>
                <nav className="grid gap-1 px-4" aria-label="Мобильді мәзір">
                  {links.map(([to, label]) => (
                    <NavLink
                      key={to}
                      to={to}
                      onClick={() => setOpen(false)}
                      className={({ isActive }) => cn("rounded-md px-3 py-3 font-medium", isActive && "bg-accent")}
                    >
                      {label}
                    </NavLink>
                  ))}
                </nav>
              </SheetContent>
            </Sheet>
          </div>
        </div>
      </header>

      <main id="main" className="flex-1">
        <Outlet />
      </main>

      <footer className="bg-surface mt-20 border-t">
        <div className="page grid gap-8 py-10 sm:grid-cols-[1fr_auto]">
          <div className="space-y-3">
            <Logo />
            <p className="text-muted-foreground max-w-md text-sm">
              №8 зертханалық жұмысқа арналған оқу жобасы. Клуб ойдан шығарылған, төлем демонстрациялық. Авторы: Селбай Омар.
            </p>
          </div>
          <nav aria-label="Қосымша мәзір" className="text-muted-foreground grid content-start gap-2 text-sm">
            <Link to="/booking" className="hover:text-foreground flex items-center gap-2">
              <CalendarClock className="size-4" /> Орын брондау
            </Link>
            <Link to="/qa" className="hover:text-foreground flex items-center gap-2">
              <FlaskConical className="size-4" /> Тест нәтижелері
            </Link>
            <Link to="/defense" className="hover:text-foreground flex items-center gap-2">
              <Presentation className="size-4" /> Жобаны қорғау
            </Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
