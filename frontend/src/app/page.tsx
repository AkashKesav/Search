import { JobsBrowser } from "@/components/JobsBrowser";

export default function Page() {
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Find your next role</h1>
        <p className="text-sm text-slate-600">
          Search open jobs by meaning and filters, then save the ones you like.
        </p>
      </div>
      <JobsBrowser />
    </div>
  );
}
