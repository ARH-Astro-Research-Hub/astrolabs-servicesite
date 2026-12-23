import { notFound } from "next/navigation";
import { services } from "../../ui/api";
import { Workspace } from "../../ui/workspace";

type Props = {
  params: Promise<{ section?: string[] }>;
  searchParams: Promise<{ profile?: string }>;
};
export default async function ServicePage({ params, searchParams }: Props) {
  const segments = (await params).section ?? [];
  const slug = segments[0] ?? "";
  if (
    segments.length > 1 ||
    (slug && slug !== "new-profile" && !services.some((s) => s.slug === slug))
  )
    notFound();
  const { profile } = await searchParams;
  return (
    <Workspace key={slug + (profile ?? "")} slug={slug} requested={profile} />
  );
}
