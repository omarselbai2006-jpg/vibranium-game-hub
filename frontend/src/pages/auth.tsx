import { type FormEvent, useState } from "react";
import { Link, Navigate, useSearchParams } from "react-router-dom";
import { ChladniFigure } from "@/components/chladni";
import { Field } from "@/components/field";
import { Button } from "@/components/ui/button";
import { api, queryClient, useAction, type User, useSession } from "@/lib/api";

export default function AuthPage({ register }: { register?: boolean }) {
  const [params] = useSearchParams();
  const next = params.get("next") ?? "";
  // Тек осы сайттың ішіне бағыттаймыз (open redirect қорғанысы)
  const target = /^\/(?![/\\])/.test(next) ? next : "/account";
  const { user } = useSession();
  const [fromStart] = useState(() => Boolean(user));
  const submit = useAction(
    (data: Record<string, string>) =>
      api<{ user: User }>(register ? "/auth/register" : "/auth/login", "POST", data),
    {
      silent: true,
      onSuccess: (session) => {
        // Ортақ компьютерде алдыңғы адамның кэштегі деректері көрінбеуі керек
        queryClient.removeQueries({ type: "inactive" });
        queryClient.setQueryData(["/me"], session.user);
      },
    },
  );
  if (user && (!fromStart || submit.isSuccess || !next)) return <Navigate to={target} replace />;

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    submit.mutate(Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>);
  };
  const errors = submit.error?.fields ?? {};
  const other = `${register ? "/login" : "/register"}${next ? `?next=${encodeURIComponent(next)}` : ""}`;

  return (
    <div className="relative isolate grid min-h-[calc(100dvh-4rem)] place-items-center overflow-hidden px-4 py-12">
      <ChladniFigure
        modes={register ? [4, 7] : [3, 5]}
        color={register ? "#00d4ff" : "#8b5cf6"}
        width={900}
        height={900}
        sharp={12}
        className="absolute top-1/2 left-1/2 -z-10 size-[max(100vw,900px)] max-w-none -translate-x-1/2 -translate-y-1/2 rotate-12 [mask-image:radial-gradient(circle,#000_30%,transparent_70%)] opacity-30"
      />
      <form onSubmit={onSubmit} noValidate className="glass w-full max-w-md space-y-5 rounded-lg border p-6 sm:p-8">
        <div>
          <h1>{register ? "Тіркелу" : "Кіру"}</h1>
          <p className="text-muted-foreground mt-2">
            {register ? "Брондау мен ойын тарихы үшін аккаунт ашыңыз." : "Брондарыңызды көру үшін аккаунтқа кіріңіз."}
          </p>
        </div>
        {register && <Field label="Есіміңіз" name="name" autoComplete="name" required error={errors.name} />}
        <Field label="Email" name="email" type="email" autoComplete="email" required error={errors.email} />
        <Field
          label="Құпиясөз"
          name="password"
          type="password"
          autoComplete={register ? "new-password" : "current-password"}
          required
          error={errors.password}
          hint={register ? "Кемінде 8 таңба, әріп пен сан болсын" : undefined}
        />
        {submit.error && Object.keys(errors).length === 0 && (
          <p role="alert" className="text-sm text-red-400">
            {submit.error.message}
          </p>
        )}
        <Button type="submit" size="lg" className="action w-full" disabled={submit.isPending}>
          {register ? "Тіркелу" : "Кіру"}
        </Button>
        <p className="text-muted-foreground text-center text-sm">
          {register ? "Аккаунтыңыз бар ма? " : "Аккаунтыңыз жоқ па? "}
          <Link to={other} replace className="text-cyan font-medium underline-offset-4 hover:underline">
            {register ? "Кіру" : "Тіркелу"}
          </Link>
        </p>
      </form>
    </div>
  );
}
