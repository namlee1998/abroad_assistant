import { SharedPack } from "./shared-pack";

export default function SharePage({ params, searchParams }: { params: { packId: string }; searchParams: { token?: string } }) {
  return <SharedPack packId={params.packId} initialToken={searchParams.token || ""} />;
}
