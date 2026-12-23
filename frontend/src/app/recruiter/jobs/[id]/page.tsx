import { redirect } from "next/navigation";

export default async function RecruiterJobIndexPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  redirect(`/recruiter/jobs/${encodeURIComponent(id)}/applicants`);
}
