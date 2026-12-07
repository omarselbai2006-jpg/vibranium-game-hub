import { QueryClientProvider } from "@tanstack/react-query";
import { MotionConfig } from "framer-motion";
import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { Toaster } from "sonner";
import { Loading } from "@/components/common";
import { Layout } from "@/components/layout";
import { Button } from "@/components/ui/button";
import { queryClient } from "@/lib/api";
import Home from "@/pages/home";
import "./index.css";

const Booking = lazy(() => import("@/pages/booking"));
const Games = lazy(() => import("@/pages/games"));
const Auth = lazy(() => import("@/pages/auth"));
const Account = lazy(() => import("@/pages/account"));
const Admin = lazy(() => import("@/pages/admin"));
const Qa = lazy(() => import("@/pages/qa"));
const Defense = lazy(() => import("@/pages/defense"));

function NotFound() {
  return (
    <div className="page flex min-h-[60vh] flex-col items-start justify-center gap-4">
      <h1>Мұндай бет жоқ</h1>
      <p className="text-muted-foreground">Сілтеме ескірген немесе қате терілген.</p>
      <Button asChild className="action">
        <Link to="/">Басты бетке өту</Link>
      </Button>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <MotionConfig reducedMotion="user">
        <BrowserRouter>
          <Suspense fallback={<Loading className="page py-24" />}>
            <Routes>
              <Route element={<Layout />}>
                <Route index element={<Home />} />
                <Route path="booking" element={<Booking />} />
                <Route path="games" element={<Games />} />
                <Route path="login" element={<Auth key="login" />} />
                <Route path="register" element={<Auth key="register" register />} />
                <Route path="account" element={<Account />} />
                <Route path="admin" element={<Admin />} />
                <Route path="qa" element={<Qa />} />
                <Route path="defense" element={<Defense />} />
                <Route path="*" element={<NotFound />} />
              </Route>
            </Routes>
          </Suspense>
        </BrowserRouter>
        <Toaster theme="dark" richColors position="bottom-center" />
      </MotionConfig>
    </QueryClientProvider>
  </StrictMode>,
);
