import { StreamDemo } from "@/components/StreamDemo";

export default function HomePage() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-8 sm:px-6 sm:py-12">
      <header className="flex flex-col gap-2">
        <h1 className="text-2xl font-semibold">Reps Search</h1>
        <p className="text-muted">
          Skeleton check: the answer below is a fake one. It only proves that text streams from the
          API to this page word by word.
        </p>
      </header>
      <StreamDemo />
    </main>
  );
}
