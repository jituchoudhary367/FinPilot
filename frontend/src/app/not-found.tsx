import Link from "next/link";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export default function NotFound(): React.JSX.Element {
  return (
    <div className="flex min-h-[50vh] items-center justify-center">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle>Page not found</CardTitle>
          <CardDescription>
            The requested route does not exist in the FinPilot Phase 1 foundation.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">
            Check the URL or return to the platform foundation home view.
          </p>
        </CardContent>
        <CardFooter>
          <Link href="/">
            <Button variant="default">Return home</Button>
          </Link>
        </CardFooter>
      </Card>
    </div>
  );
}
