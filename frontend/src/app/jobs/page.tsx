import { JobsBrowser } from "@/components/JobsBrowser";

export default function Page() {
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold text-slate-900">Jobs</h1>
      <JobsBrowser />
    </div>
  );
}
